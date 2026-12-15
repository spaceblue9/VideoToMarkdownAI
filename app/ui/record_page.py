"""Round 3: หน้า Record — อัดเสียงจากลำโพง (WASAPI loopback) + realtime transcription.

Architecture (หลักฐาน spike 2026-12-15 + บั๊ก #31):
- capture thread: Recorder.run() อัด wav + ส่ง AudioWindow เข้า queue
- STT thread: ดึงแต่ละหน้าต่าง -> WhisperEngine -> emit segment (offset + start/end)
- worker thread ห้ามแตะ widget ตรง: ทุกอย่างผ่าน bridge (QObject + Signal,
   queued connection ไป GUI thread — แพทเทิร์นเดียวกับ QueuePage._RefreshBridge)
- privacy: เสียงไม่ออกนอกเครื่อง (STT local); ไฟล์ wav ถาวรเมื่อผู้ใช้กด save เท่านั้น
"""
from __future__ import annotations

import tempfile
import threading
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..core.models import format_timestamp


def build_transcript_markdown(segments: list[tuple[float, float, str]],
                              duration_seconds: float) -> str:
    """Transcript เป็น Markdown (timestamp คลิก-อ่านได้) — ใช้ทั้ง export และ preview."""
    lines = [
        "---",
        "title: Realtime Transcript (Record)",
        f"duration_seconds: {round(duration_seconds, 1)}",
        f"generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "---",
        "",
        "# Realtime Transcript",
        "",
    ]
    for start, end, text in segments:
        lines.append(f"- **[{format_timestamp(start)} → {format_timestamp(end)}]** {text}")
    if not segments:
        lines.append("_(ไม่พบข้อความเสียงระหว่าง การอัด)_")
    return "\n".join(lines) + "\n"


class _RecordBridge(QtCore.QObject):
    """Worker thread -> GUI thread: level meter, segment, สถานะจบ, error (bug #31 pattern)."""

    level = QtCore.Signal(float)          # 0..1
    segment = QtCore.Signal(float, float, str)  # start, end, text
    recorder_error = QtCore.Signal(str)
    recorder_done = QtCore.Signal(str, float)   # wav path, duration


class RecordPage(QtWidgets.QWidget):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self._bridge = _RecordBridge(self)
        self._bridge.level.connect(self._on_level)
        self._bridge.segment.connect(self._on_segment)
        self._bridge.recorder_error.connect(self._on_error)
        self._bridge.recorder_done.connect(self._on_done)

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._stt_stop = threading.Event()
        self._recorded_wav: Path | None = None
        self._recorded_duration = 0.0
        self._segments: list[tuple[float, float, str]] = []

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        h = QtWidgets.QLabel("Record — อัดเสียงจากลำโพง")
        h.setObjectName("h2")
        hint = QtWidgets.QLabel(
            "ถอดเสียง (STT) ทำงานในเครื่องเท่านั้น — เสียงไม่ออกนอกเครื่อง; "
            "ระหว่างอัดข้อความจะขึ้นแบบ realtime")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(h)
        lay.addWidget(hint)

        # --- การ์ดควบคุม ---
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        cl = QtWidgets.QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(10)
        ct = QtWidgets.QLabel("การอัดเสียง")
        ct.setObjectName("cardTitle")
        cl.addWidget(ct)

        row_dev = QtWidgets.QHBoxLayout()
        row_dev.addWidget(QtWidgets.QLabel("แหล่งเสียง (loopback):"))
        self.device_combo = QtWidgets.QComboBox()
        self.btn_refresh = QtWidgets.QPushButton("รีเฟรช")
        self.btn_refresh.clicked.connect(self.refresh_devices)
        row_dev.addWidget(self.device_combo, 1)
        row_dev.addWidget(self.btn_refresh)
        cl.addLayout(row_dev)

        row_ctrl = QtWidgets.QHBoxLayout()
        self.btn_record = QtWidgets.QPushButton("Record")
        self.btn_record.setObjectName("primary")
        self.btn_stop = QtWidgets.QPushButton("Stop")
        self.elapsed = QtWidgets.QLabel("00:00")
        self.elapsed.setObjectName("h2")
        self.level_bar = QtWidgets.QProgressBar()
        self.level_bar.setRange(0, 100)
        self.level_bar.setTextVisible(False)
        self.btn_record.clicked.connect(self.start_recording)
        self.btn_stop.clicked.connect(self.stop_recording)
        row_ctrl.addWidget(self.btn_record)
        row_ctrl.addWidget(self.btn_stop)
        row_ctrl.addWidget(self.elapsed)
        row_ctrl.addWidget(self.level_bar, 1)
        cl.addLayout(row_ctrl)
        # สถานะการถอดเสียงค้าง (bug #41): Stop แล้ว STT ยังถอด backlog ต่อ
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName("hint")
        cl.addWidget(self.status_label)
        lay.addWidget(card)

        # --- transcript realtime ---
        self.transcript = QtWidgets.QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlaceholderText(
            "ข้อความที่ถอดได้จะแสดงที่นี่แบบ realtime (ช่วงละ ~5 วินาที)")
        lay.addWidget(self.transcript, 1)

        # --- save (เปิดหลังอัดจบ) ---
        row_save = QtWidgets.QHBoxLayout()
        self.btn_save_wav = QtWidgets.QPushButton("บันทึกไฟล์เสียง (.wav)…")
        self.btn_save_md = QtWidgets.QPushButton("บันทึก Transcript (.md)…")
        self.btn_save_wav.clicked.connect(self._save_wav)
        self.btn_save_md.clicked.connect(self._save_md)
        row_save.addWidget(self.btn_save_wav)
        row_save.addWidget(self.btn_save_md)
        row_save.addStretch(1)
        lay.addLayout(row_save)

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick_elapsed)
        self._start_time = 0.0

        self.refresh_devices()
        self.set_running(False)
        self._set_save_enabled(False)

    # ------------------------------------------------------------------
    # device list
    def refresh_devices(self):
        from ..audio.capture import default_loopback, list_loopback_devices

        self.device_combo.clear()
        try:
            devices = list_loopback_devices()
        except Exception as e:  # ไม่มี package / ไม่มีอุปกรณ์
            self.device_combo.addItem("(ไม่พบอุปกรณ์ loopback)", None)
            self._device_hint(str(e))
            return
        if not devices:
            self.device_combo.addItem("(ไม่พบอุปกรณ์ loopback)", None)
            return
        for d in devices:
            self.device_combo.addItem(f"{d.name} ({d.sample_rate} Hz)", d)
        dl = default_loopback()
        if dl is not None:
            idx = self.device_combo.findData(dl)
            if idx >= 0:
                self.device_combo.setCurrentIndex(idx)

    def _device_hint(self, msg: str):
        self.transcript.setPlaceholderText(f"โหลดรายการอุปกรณ์ไม่สำเร็จ: {msg}")

    # ------------------------------------------------------------------
    # record control
    def start_recording(self):
        dev = self.device_combo.currentData()
        if dev is None:
            QtWidgets.QMessageBox.warning(self, "Record", "ไม่พบอุปกรณ์ loopback — กดรีเฟรชแล้วลองใหม่")
            return
        self.transcript.clear()
        self._segments = []
        self._recorded_wav = None
        self._recorded_duration = 0.0
        self._stop_event.clear()
        self._stt_stop.clear()
        self.set_running(True)
        self._set_save_enabled(False)
        self._start_time = time.time()
        self.elapsed.setText("00:00")
        self.status_label.setText("")
        self._timer.start()
        self._thread = threading.Thread(target=self._run_recorder, args=(dev,),
                                        name="videomd-record", daemon=True)
        self._thread.start()

    def stop_recording(self):
        self._stop_event.set()
        self.btn_stop.setEnabled(False)  # กันกดซ้ำระหว่างรอ worker ปิดตัว
        # bug #41: การอัดจบทันทีที่กด Stop — จับเวลาเลย ไม่ต้องรอ STT ถอด backlog
        # (ถ้ารอจนถอดหมด ผู้ใช้จะเห็นเวลายังเดิน + ข้อความยังขึ้นต่อ ดูเหมือนยังไม่หยุด)
        self._timer.stop()
        secs = int(time.time() - self._start_time)
        self.elapsed.setText(f"{secs // 60:02d}:{secs % 60:02d}")
        self.status_label.setText("กด Stop แล้ว — กำลังถอดเสียงส่วนที่เหลือ (ข้อความจะขึ้นต่อจนครบ)…")

    def set_running(self, running: bool):
        """Gating ปุ่ม/combo ตามสถานะ — แยกเป็นเมธอดเพื่อทดสอบได้ไม่ต้องมี thread จริง."""
        self.btn_record.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.device_combo.setEnabled(not running)
        self.btn_refresh.setEnabled(not running)

    def _tick_elapsed(self):
        secs = int(time.time() - self._start_time)
        self.elapsed.setText(f"{secs // 60:02d}:{secs % 60:02d}")

    # ------------------------------------------------------------------
    # worker threads (capture + STT) — ไม่แตะ widget ตรง (bug #31)
    def _run_recorder(self, dev):
        from ..audio.capture import Recorder

        tmpdir = Path(tempfile.mkdtemp(prefix="videomd_record_"))
        wav_path = tmpdir / "recording.wav"
        windows_dir = tmpdir / "windows"
        rec = Recorder(dev, wav_path, windows_dir, stop_event=self._stop_event,
                       on_level=self._bridge.level.emit)
        try:
            # STT thread: กินหน้าต่างจาก queue -> transcribe -> emit
            stt = threading.Thread(target=self._run_stt, args=(rec.window_queue,),
                                   name="videomd-stt", daemon=True)
            stt.start()
            duration = rec.run()  # บล็อกจน stop_event (sentinel ออกใน finally ของ run)
            self._stt_stop.set()
            stt.join(timeout=300)
            self._recorded_duration = duration
            self._bridge.recorder_done.emit(str(wav_path), duration)
        except Exception as e:
            self._stt_stop.set()
            self._bridge.recorder_error.emit(str(e))

    def _run_stt(self, window_queue):
        from ..audio.capture import WINDOW_SECONDS, offset_segments
        from ..transcription.whisper_engine import STTOptions, WhisperEngine

        try:
            engine = WhisperEngine(STTOptions(
                model=self.cfg.stt_model,
                device=self.cfg.stt_device,
                compute_type=self.cfg.stt_compute_type,
                language=self.cfg.stt_language,
                vad=self.cfg.stt_vad,
            ))
        except Exception:
            return
        while True:
            try:
                item = window_queue.get(timeout=0.2)
            except Exception:  # queue.Empty
                if self._stt_stop.is_set() and window_queue.empty():
                    return
                continue
            if item is None:
                return
            try:
                t = engine.transcribe(item.wav_path, video_id="record-live",
                                      duration_seconds=WINDOW_SECONDS)
            except Exception:
                continue
            for start, end, text in offset_segments(t.segments, item.offset_seconds):
                if text.strip():
                    self._bridge.segment.emit(start, end, text)

    # ------------------------------------------------------------------
    # bridge slots (GUI thread)
    def _on_level(self, value: float):
        self.level_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def _on_segment(self, start: float, end: float, text: str):
        self._segments.append((start, end, text))
        self.transcript.appendPlainText(
            f"[{format_timestamp(start)} → {format_timestamp(end)}] {text}")

    def _on_error(self, msg: str):
        self._finish_ui(f"อัดไม่สำเร็จ: {msg}", error=True)

    def _on_done(self, wav_path: str, duration: float):
        self._recorded_wav = Path(wav_path)
        self._recorded_duration = duration
        self._finish_ui(f"อัดเสร็จ ({format_timestamp(duration)}) — บันทึกไฟล์เสียงหรือ Transcript ได้",
                        error=False)

    def _finish_ui(self, status: str, error: bool):
        self._timer.stop()
        self.set_running(False)
        self._set_save_enabled(not error and self._recorded_wav is not None)
        self.status_label.setText(status)

    def _set_save_enabled(self, enabled: bool):
        self.btn_save_wav.setEnabled(enabled)
        self.btn_save_md.setEnabled(enabled)

    # ------------------------------------------------------------------
    # save
    def _save_wav(self):
        if self._recorded_wav is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "บันทึกไฟล์เสียง", "recording.wav", "WAV audio (*.wav)")
        if not path:
            return
        try:
            Path(path).write_bytes(self._recorded_wav.read_bytes())
            QtWidgets.QMessageBox.information(self, "Record", f"บันทึกแล้ว: {path}")
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Record", f"บันทึกไม่สำเร็จ: {e}")

    def _save_md(self):
        if self._recorded_wav is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "บันทึก Transcript", "transcript.md", "Markdown (*.md)")
        if not path:
            return
        try:
            md = build_transcript_markdown(self._segments, self._recorded_duration)
            Path(path).write_text(md, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "Record", f"บันทึกแล้ว: {path}")
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Record", f"บันทึกไม่สำเร็จ: {e}")
