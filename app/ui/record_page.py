"""Round 3: หน้า Record — อัดเสียงจากลำโพง (WASAPI loopback) + realtime transcription.

Round 4: + realtime translation (checkbox + ภาษาเป้าหมาย) — ข้อความที่ STT ถอดได้
จะถูกส่งไปแปลที่ provider ที่ผู้ใช้ตั้งไว้ (มี privacy gate + badge แสดงปลายทางชัดๆ)

Architecture (หลักฐาน spike 2026-12-15 + บั๊ก #31):
- capture thread: Recorder.run() อัด wav + ส่ง AudioWindow เข้า queue
- STT thread: ดึงแต่ละหน้าต่าง -> WhisperEngine -> emit segment (offset + start/end)
- translation thread (Round 4): กิน segment ที่ STT emit -> provider.generate -> emit คำแปล
- worker thread ห้ามแตะ widget ตรง: ทุกอย่างผ่าน bridge (QObject + Signal,
   queued connection ไป GUI thread — แพทเทิร์นเดียวกับ QueuePage._RefreshBridge)
- privacy: เสียงไม่ออกนอกเครื่อง (STT local); ข้อความจะออกนอกเครื่องเฉพาะเมื่อ
   ผู้ใช้เปิด checkbox แปล และผ่าน gate (provider ตั้งไว้ + cloud opt-in ถ้าเป็น cloud)
"""
from __future__ import annotations

import queue
import tempfile
import threading
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..core.models import format_timestamp
from ..translation.service import (
    LANG_CHOICE_AUTO,
    LANG_CHOICE_EN,
    LANG_CHOICE_TH,
    translation_availability,
)


def rolling_context(texts: list[str], max_chars: int = 200) -> str:
    """Round 4.1: context จากท่อนที่ถอดแล้วล่าสุด (pure — test ได้ง่าย).

    ใช้เป็น initial_prompt ของหน้าต่างถัดไป — ต่อบทความข้ามหน้าต่าง กันประโยค
    ถูกตัดกลางขอบ + ภาษาไม่สลับตอน auto-detect ต่อหน้าต่าง
    """
    joined = " ".join(t.strip() for t in texts if t and t.strip())
    return joined[-max_chars:] if joined else ""


class RepeatGuard:
    """บั๊ก #42: กัน Whisper hallucination loop บนหน้า Record.

    เสียงเพลง/เงียบ/คุณภาพต่ำ ทำให้โมเดล output ข้อความเดิมหรือคล้ายเดิมซ้ำ
    ข้ามหน้าต่าง 5 วิ (พบจาก manual check: ประโยคเดิมซ้ำ 7-12 ครั้งต่อเนื่อง
    หลายสิบวินาที) — guard นี้เก็บเฉพาะ occurrence แรกแล้วตัดที่คล้ายกับ
    ข้อความที่เก็บไว้ล่าสุดเกินเกณฑ์ (SequenceMatcher ratio >= similarity)

    ข้อความที่ถูกตัดจะไม่ถูกส่งเข้า rolling_context ด้วย (กัน context ป้อน
    fuel ให้ loop) และ trade-off: ท่อนซ้ำโดยเจตนา (เช่น ท่อนฮุกเพลง) จะถูก
    ยุบเหลือครั้งเดียว — เหมาะกับเนื้อหาบรรยาย/เสียงพูดซึ่งเป็น use case หลัก

    pure + stateful ในตัว — test ได้ไม่ต้องมี audio จริง
    """

    def __init__(self, similarity: float = 0.85, history: int = 2):
        self._similarity = similarity
        self._history = max(1, history)
        self._recent: list[str] = []

    @staticmethod
    def _normalize(text: str) -> str:
        # เก็บเฉพาะอักษร/ตัวเลข lowercase — ตัดเว้นวรรค/เครื่องหมาย/ตัวพิมพ์
        return "".join(ch for ch in text.lower() if ch.isalnum())

    def accept(self, text: str) -> bool:
        """True = ข้อความใหม่ (ให้แสดง); False = ซ้ำข้อความล่าสุด (ให้ตัดทิ้ง)."""
        import difflib

        norm = self._normalize(text)
        if not norm:
            return False
        for prev in self._recent:
            if difflib.SequenceMatcher(None, norm, prev).ratio() >= self._similarity:
                return False
        self._recent.append(norm)
        if len(self._recent) > self._history:
            del self._recent[0]
        return True


def build_transcript_markdown(segments: list[tuple[float, float, str]],
                              duration_seconds: float,
                              translations: dict[tuple[float, float], str] | None = None
                              ) -> str:
    """Transcript เป็น Markdown (timestamp คลิก-อ่านได้) — ใช้ทั้ง export และ preview.

    translations (Round 4): map (start, end) -> คำแปล; แสดงเป็นบรรทัดย่อยใต้ท่อนต้นฉบับ.
    """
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
    translations = translations or {}
    for start, end, text in segments:
        lines.append(f"- **[{format_timestamp(start)} → {format_timestamp(end)}]** {text}")
        tr = translations.get((start, end))
        if tr:
            lines.append(f"  - **แปล:** {tr}")
    if not segments:
        lines.append("_(ไม่พบข้อความเสียงระหว่าง การอัด)_")
    return "\n".join(lines) + "\n"


class _RecordBridge(QtCore.QObject):
    """Worker thread -> GUI thread: level meter, segment, สถานะจบ, error (bug #31 pattern)."""

    level = QtCore.Signal(float)          # 0..1
    segment = QtCore.Signal(float, float, str)  # start, end, text
    recorder_error = QtCore.Signal(str)
    recorder_done = QtCore.Signal(str, float)   # wav path, duration
    translation = QtCore.Signal(float, float, str)   # Round 4: start, end, translated
    translation_error = QtCore.Signal(str)          # Round 4: fail_once -> หยุดแปล (ไม่ spam)


class RecordPage(QtWidgets.QWidget):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self._bridge = _RecordBridge(self)
        self._bridge.level.connect(self._on_level)
        self._bridge.segment.connect(self._on_segment)
        self._bridge.recorder_error.connect(self._on_error)
        self._bridge.recorder_done.connect(self._on_done)
        self._bridge.translation.connect(self._on_translation)
        self._bridge.translation_error.connect(self._on_translation_error)

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._stt_stop = threading.Event()
        self._recorded_wav: Path | None = None
        self._recorded_duration = 0.0
        self._segments: list[tuple[float, float, str]] = []
        # Round 4: translation state — key = (start, end) ของท่อนต้นฉบับ
        self._translations: dict[tuple[float, float], str] = {}
        self._translate_queue: queue.Queue[tuple | None] = queue.Queue()
        self._translate_thread: threading.Thread | None = None
        self._translate_enabled = False
        self._translate_lang_choice = LANG_CHOICE_AUTO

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
        # --- Round 4: realtime translation (opt-in ชัดเจน + badge ปลายทาง) ---
        row_tr = QtWidgets.QHBoxLayout()
        self.translate_check = QtWidgets.QCheckBox("แปล realtime")
        self.translate_lang = QtWidgets.QComboBox()
        self.translate_lang.addItem("อัตโนมัติ (สลับตามภาษาต้นฉบับ)", LANG_CHOICE_AUTO)
        self.translate_lang.addItem("อังกฤษ", LANG_CHOICE_EN)
        self.translate_lang.addItem("ไทย", LANG_CHOICE_TH)
        self.translate_check.toggled.connect(self.refresh_translation_gate)
        row_tr.addWidget(self.translate_check)
        row_tr.addWidget(self.translate_lang)
        row_tr.addStretch(1)
        cl.addLayout(row_tr)
        self.translate_dest = QtWidgets.QLabel("")
        self.translate_dest.setObjectName("hint")
        self.translate_dest.setWordWrap(True)
        cl.addWidget(self.translate_dest)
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
        self.refresh_translation_gate()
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
    # Round 4: translation gate (privacy — ผู้ใช้ต้องเห็นปลายทางก่อนเปิดใช้)
    def refresh_translation_gate(self):
        """อัปเดต badge ปลายทาง + ล็อก/ปลดล็อก combo; ถ้า gate ไม่ผ่านและผู้ใช้
        ติ๊กเปิดอยู่ → ปลดติ๊กให้ (ไม่ปล่อยมีการแปลเงียบๆ ที่ผู้ใช้ไม่ตั้งใจ)."""
        ok, reason, dest = translation_availability(self.cfg)
        self.translate_lang.setEnabled(ok)
        if ok:
            self.translate_dest.setText(
                f"การแปลจะส่งข้อความ (ไม่ใช่ไฟล์เสียง) ไปที่: {dest} — "
                "ตรวจสอบว่า trusting provider นี้ก่อนเปิดใช้")
            if not self.translate_check.isEnabled():
                self.translate_check.setEnabled(True)
        else:
            self.translate_dest.setText(f"การแปลใช้ไม่ได้: {reason}")
            if self.translate_check.isChecked():
                self.translate_check.blockSignals(True)
                self.translate_check.setChecked(False)
                self.translate_check.blockSignals(False)

    # ------------------------------------------------------------------
    # record control
    def start_recording(self):
        dev = self.device_combo.currentData()
        if dev is None:
            QtWidgets.QMessageBox.warning(self, "Record", "ไม่พบอุปกรณ์ loopback — กดรีเฟรชแล้วลองใหม่")
            return
        self.transcript.clear()
        self._segments = []
        self._translations = {}
        self._recorded_wav = None
        self._recorded_duration = 0.0
        self._stop_event.clear()
        self._stt_stop.clear()
        # Round 4: snapshot สถานะแปลตอนเริ่ม (คอนโทรลล็อกระหว่างอัด — ค่าไม่เปลี่ยนกลางทาง)
        self._translate_enabled = self.translate_check.isChecked()
        self._translate_lang_choice = self.translate_lang.currentData() or LANG_CHOICE_AUTO
        while not self._translate_queue.empty():
            self._translate_queue.get_nowait()
        self.set_running(True)
        self._set_save_enabled(False)
        self._start_time = time.time()
        self.elapsed.setText("00:00")
        self.status_label.setText("")
        self._timer.start()
        if self._translate_enabled:
            self._translate_thread = threading.Thread(target=self._run_translation,
                                                      name="videomd-translate", daemon=True)
            self._translate_thread.start()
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
        # Round 4: คอนโทรลล็อกระหว่างอัด (ค่า snapshot ไปแล้วตอน start);
        # ปลดล็อกตาม gate จริงของ provider (ไม่ enabled ซ้อนเมื่อ gate ไม่ผ่าน)
        if running:
            self.translate_check.setEnabled(False)
            self.translate_lang.setEnabled(False)
        else:
            self.translate_check.setEnabled(True)
            self.refresh_translation_gate()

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
            self._finish_translation_queue()
            return
        context = ""  # Round 4.1: initial_prompt ต่อเนื่องข้ามหน้าต่าง STT
        guard = RepeatGuard()  # บั๊ก #42: ตัด hallucination loop (ข้อความซ้ำข้ามหน้าต่าง)
        while True:
            try:
                item = window_queue.get(timeout=0.2)
            except Exception:  # queue.Empty
                if self._stt_stop.is_set() and window_queue.empty():
                    break
                continue
            if item is None:
                break
            try:
                # Round 4.1: สลับ context หน้าต่างก่อนเป็น initial_prompt
                t = engine.transcribe(item.wav_path, video_id="record-live",
                                      duration_seconds=WINDOW_SECONDS,
                                      initial_prompt=context)
            except Exception:
                continue
            texts: list[str] = []
            for start, end, text in offset_segments(t.segments, item.offset_seconds):
                # บั๊ก #42: guard.accept() = False -> ข้อความซ้ำ (loop) ไม่แสดง
                # และไม่เข้า context (ตัด fuel ของ loop) และไม่เข้าคิวแปล
                if text.strip() and guard.accept(text):
                    texts.append(text)
                    self._bridge.segment.emit(start, end, text)
                    if self._translate_enabled:
                        self._translate_queue.put((start, end, text))
            if texts:
                context = rolling_context(texts[-2:])
        self._finish_translation_queue()

    def _finish_translation_queue(self):
        """ส่ง sentinel ให้ translation thread — ต้องถูกเรียกทุก exit path ของ STT."""
        if self._translate_enabled:
            self._translate_queue.put(None)

    def _run_translation(self):
        """Round 4 worker: แปลท่อนที่ STT emit ผ่าน provider (asyncio.run ต่อคำเรียก).

        กติกา: provider ล้ม = emit translation_error ครั้งเดียวแล้วหยุดแปล (ไม่มี
        implicit fallback ข้าม provider — AC-10); การอัด/ถอดเสียงยังทำงานต่อ.
        """
        import asyncio

        from ..providers.manager import create_provider
        from ..translation.service import TranslationService, resolve_target_lang

        try:
            provider = create_provider(self.cfg.provider)
            service = TranslationService(provider)
        except Exception as e:
            self._bridge.translation_error.emit(f"สร้าง provider ไม่ได้: {e}")
            self._drain_translate_queue()
            return
        failed = False
        while True:
            item = self._translate_queue.get()
            if item is None:
                break
            if failed:
                continue  # drain เก็บของค้างโดยไม่เรียก provider ต่อ
            start, end, text = item
            try:
                target = resolve_target_lang(text, self._translate_lang_choice)
                out = asyncio.run(service.translate(text, target))
                if out:
                    self._bridge.translation.emit(start, end, out)
            except Exception as e:
                failed = True
                self._bridge.translation_error.emit(str(e))

    def _drain_translate_queue(self):
        while True:
            try:
                self._translate_queue.get_nowait()
            except Exception:
                return

    # ------------------------------------------------------------------
    # bridge slots (GUI thread)
    def _on_level(self, value: float):
        self.level_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def _on_segment(self, start: float, end: float, text: str):
        self._segments.append((start, end, text))
        self.transcript.appendPlainText(
            f"[{format_timestamp(start)} → {format_timestamp(end)}] {text}")

    def _on_translation(self, start: float, end: float, text: str):
        """Round 4: คำแปลแสดงเป็นบรรทัดย่อยใต้ท่อนต้นฉบับ (indented)."""
        self._translations[(start, end)] = text
        self.transcript.appendPlainText(f"        ⟶ {text}")

    def _on_translation_error(self, msg: str):
        self.translate_dest.setText(f"การแปลหยุดทำงาน (การอัดยังไปต่อ): {msg}")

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
            md = build_transcript_markdown(self._segments, self._recorded_duration,
                                           self._translations)
            Path(path).write_text(md, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "Record", f"บันทึกแล้ว: {path}")
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Record", f"บันทึกไม่สำเร็จ: {e}")
