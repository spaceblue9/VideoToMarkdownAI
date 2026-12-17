"""Import page — เลือกไฟล์/โฟลเดอร์, ลิงก์ YouTube (#50), สร้าง job, เริ่ม queue worker."""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..core.errors import AppError, VideoInvalid
from ..media.formats import SUPPORT_FILTER, SUPPORTED_SUFFIXES, is_supported_media, scan_media_files
from ..media.youtube import default_download_dir, validate_youtube_url
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from ..storage.video_repository import VideoRepository


def _err_text(e: AppError) -> str:
    """ข้อความ error สำหรับ dialog: Thai message ก่อน + detail ต่อท้าย (ตัดยาว)."""
    if e.detail:
        return f"{e.user_message_th}\n{e.detail}"[:600]
    return e.user_message_th


class _DownloadBridge(QtCore.QObject):
    """#50 + บั๊ก #31: worker ดาวน์โหลดห้าม touch widget ตรง — progress/done/fail
    เป็น Signal บน QObject (thread affinity = GUI) → emit จาก worker thread ปลอดภัย
    Qt จะ queue การเรียก receiver ไปที่ GUI thread เอง (queued connection)."""

    progress = QtCore.Signal(str, float)
    done = QtCore.Signal(str)
    fail = QtCore.Signal(str)


class _DownloadWorker(QtCore.QRunnable):
    """#50: ดาวน์โหลด YouTube ใน background thread.

    บั๊ก #27: PySide6 6.12 — QRunnable ไม่มี Signal ที่ใช้ได้ → รายงานผลผ่าน
    bridge QObject (_DownloadBridge) ซึ่ง emit จาก thread ไหนก็ได้อย่างปลอดภัย.
    """

    def __init__(self, url: str, dest_dir: Path, ffmpeg_path: str,
                 with_video: bool, bridge: _DownloadBridge):
        super().__init__()
        self.url = url
        self.dest_dir = dest_dir
        self.ffmpeg_path = ffmpeg_path
        self.with_video = with_video
        self._bridge = bridge
        self._cancel = False
        self._finished = threading.Event()

    def cancel(self):
        self._cancel = True

    def wait_finished(self, timeout: float | None = None) -> bool:
        return self._finished.wait(timeout)

    def run(self):  # noqa: D102 — QRunnable entry
        from ..media.youtube import download_youtube

        try:
            path = download_youtube(
                self.url, self.dest_dir, ffmpeg_path=self.ffmpeg_path,
                with_video=self.with_video,
                progress_cb=lambda stage, frac: self._bridge.progress.emit(stage, frac),
                cancel_cb=lambda: self._cancel,
            )
            self._bridge.done.emit(str(path))
        except AppError as e:
            self._bridge.fail.emit(_err_text(e))
        except Exception as e:  # defensive: never kill the thread pool
            self._bridge.fail.emit(f"เกิดข้อผิดพลาดที่ไม่ทราบสาเหตุ: {e}"[:600])
        finally:
            self._finished.set()


class ImportPage(QtWidgets.QWidget):
    job_enqueued = QtCore.Signal()

    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.setAcceptDrops(True)  # A3: ลากไฟล์/โฟลเดอร์วิดีโอ/เสียงมาวางได้
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)
        h = QtWidgets.QLabel("นำเข้าวิดีโอ/เสียง (MP4, WAV, MP3, ...)")
        h.setObjectName("h2")
        exts = ", ".join(sorted(s.lstrip(".") for s in SUPPORTED_SUFFIXES))
        hint = QtWidgets.QLabel(
            f"เลือกไฟล์หรือโฟลเดอร์ที่มีไฟล์วิดีโอ/เสียง ({exts}) แล้วเพิ่มเข้า "
            "คิวการทำงาน — หรือลากไฟล์/โฟลเดอร์มาวางในหน้านี้ได้เลย\n"
            "ไฟล์ .wav/.mp3 ที่บันทึกจากหน้า Record นำเข้าได้โดยตรง ไม่ต้องแปลงเป็น .mp4")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(h)
        lay.addWidget(hint)

        # --- #50: แถวลิงก์ YouTube (ดาวน์โหลด → เข้า pending → เพิ่มเข้า Queue) ---
        ytl = QtWidgets.QHBoxLayout()
        self.yt_url = QtWidgets.QLineEdit()
        self.yt_url.setPlaceholderText("วางลิงก์ YouTube เช่น https://www.youtube.com/watch?v=...")
        self.chk_with_video = QtWidgets.QCheckBox("รวมวิดีโอ (mp4)")
        self.chk_with_video.setToolTip("ดาวน์โหลดพร้อมวิดีโอ — ใช้เมื่อเปิด Vision วิเคราะห์ภาพ")
        self.btn_dl = QtWidgets.QPushButton("ดาวน์โหลด")
        self.btn_dl.setObjectName("primary")
        self.btn_dl.clicked.connect(self._start_download)
        self.btn_dl_cancel = QtWidgets.QPushButton("ยกเลิก")
        self.btn_dl_cancel.setToolTip("ยกเลิกการดาวน์โหลดที่กำลังรัน")
        self.btn_dl_cancel.setEnabled(False)
        self.btn_dl_cancel.clicked.connect(self._cancel_download)
        ytl.addWidget(self.yt_url, 1)
        ytl.addWidget(self.chk_with_video)
        ytl.addWidget(self.btn_dl)
        ytl.addWidget(self.btn_dl_cancel)
        lay.addLayout(ytl)
        self.dl_bar = QtWidgets.QProgressBar()
        self.dl_bar.setTextVisible(False)
        self.dl_bar.setRange(0, 100)
        self.dl_bar.hide()
        self.dl_status = QtWidgets.QLabel("")
        self.dl_status.setObjectName("hint")
        self.dl_status.hide()
        tos = QtWidgets.QLabel(
            "หมายเหตุ: การดาวน์โหลดคลิปจาก YouTube อาจขัดเงื่อนไขการใช้งานของแพลตฟอร์ม — "
            "ใช้เพื่อการศึกษาส่วนตัวเท่านั้น")
        tos.setObjectName("hint")
        tos.setWordWrap(True)
        lay.addWidget(self.dl_bar)
        lay.addWidget(self.dl_status)
        lay.addWidget(tos)

        row = QtWidgets.QHBoxLayout()
        self.files_label = QtWidgets.QLabel("ยังไม่ได้เลือกไฟล์")
        self.files_label.setObjectName("hint")
        btn_files = QtWidgets.QPushButton("เลือกไฟล์…")
        btn_folder = QtWidgets.QPushButton("เลือกโฟลเดอร์…")
        btn_files.clicked.connect(self._choose_files)
        btn_folder.clicked.connect(self._choose_folder)
        row.addWidget(self.files_label, 1)
        row.addWidget(btn_files)
        row.addWidget(btn_folder)
        lay.addLayout(row)

        opt = QtWidgets.QHBoxLayout()
        self.chk_recursive = QtWidgets.QCheckBox("สแกนโฟลเดอร์ย่อย (recursive)")
        self.chk_recursive.setChecked(True)
        self.out_label = QtWidgets.QLabel(f"Output: {cfg.output_dir or '(เลือกเมื่อนำเข้า)'}")
        btn_out = QtWidgets.QPushButton("เลือกโฟลเดอร์ output…")
        btn_out.clicked.connect(self._choose_output)
        opt.addWidget(self.chk_recursive)
        opt.addStretch(1)
        opt.addWidget(self.out_label)
        opt.addWidget(btn_out)
        lay.addLayout(opt)

        self.pending: list[Path] = []
        self._dl_worker: _DownloadWorker | None = None
        self._dl_bridge: _DownloadBridge | None = None
        btn_enqueue = QtWidgets.QPushButton("เพิ่มเข้า Queue")
        btn_enqueue.setObjectName("primary")
        btn_enqueue.setMinimumWidth(180)
        btn_enqueue.clicked.connect(self._enqueue)
        row_enqueue = QtWidgets.QHBoxLayout()
        row_enqueue.addWidget(btn_enqueue)
        row_enqueue.addStretch(1)
        lay.addLayout(row_enqueue)
        lay.addStretch(1)

        self.db = Database()

    def _choose_files(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "เลือกไฟล์วิดีโอ/เสียง", "", SUPPORT_FILTER)
        if files:
            self.pending = [Path(f) for f in files if is_supported_media(Path(f))]
            self.files_label.setText(f"เลือกแล้ว {len(self.pending)} ไฟล์")

    def _choose_folder(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "เลือกโฟลเดอร์วิดีโอ/เสียง")
        if not d:
            return
        self.pending = scan_media_files(Path(d), recursive=self.chk_recursive.isChecked())
        self.files_label.setText(f"โฟลเดอร์ {d}: พบ {len(self.pending)} ไฟล์")

    def _choose_output(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "เลือกโฟลเดอร์ output Markdown")
        if d:
            self.cfg.output_dir = d
            self.cfg.save()
            self.out_label.setText(f"Output: {d}")

    # --- #50: ดาวน์โหลด YouTube ---
    def _start_download(self):
        url = self.yt_url.text().strip()
        if not url:
            QtWidgets.QMessageBox.information(self, "ดาวน์โหลด YouTube", "ยังไม่ได้วางลิงก์ YouTube")
            return
        try:
            clean = validate_youtube_url(url)
        except VideoInvalid as e:
            QtWidgets.QMessageBox.warning(self, "ดาวน์โหลด YouTube", _err_text(e))
            return
        try:
            ff, _ = self.cfg.resolved_ffmpeg()
        except AppError as e:
            QtWidgets.QMessageBox.warning(self, "ดาวน์โหลด YouTube", _err_text(e))
            return
        dest = default_download_dir(self.cfg.output_dir)
        bridge = _DownloadBridge()
        bridge.progress.connect(self._on_dl_progress)
        bridge.done.connect(self._on_dl_done)
        bridge.fail.connect(self._on_dl_fail)
        worker = _DownloadWorker(clean, dest, ff, self.chk_with_video.isChecked(), bridge)
        self._dl_bridge = bridge
        self._dl_worker = worker
        # ล็อกปุ่มระหว่างรัน (UX rule:ปุ่ม active ค้างไม่ได้ — ผู้ใช้ 2026-12-14)
        self.yt_url.setEnabled(False)
        self.chk_with_video.setEnabled(False)
        self.btn_dl.setEnabled(False)
        self.btn_dl_cancel.setEnabled(True)
        self.dl_bar.setValue(0)
        self.dl_bar.show()
        self.dl_status.setText("เริ่มดาวน์โหลด…")
        self.dl_status.show()
        QtCore.QThreadPool.globalInstance().start(worker)

    def _cancel_download(self):
        if self._dl_worker is not None:
            self._dl_worker.cancel()
            self.dl_status.setText("กำลังยกเลิก…")

    def _on_dl_progress(self, stage: str, frac: float):
        self.dl_bar.setValue(int(max(0.0, min(1.0, frac)) * 100))
        self.dl_status.setText(stage)

    def _on_dl_done(self, path_str: str):
        p = Path(path_str)
        if p.exists() and p not in self.pending:
            self.pending.append(p)
            self.files_label.setText(f"ดาวน์โหลดแล้ว: {p.name} — กด 'เพิ่มเข้า Queue' เพื่อเริ่มทำงาน")
        else:
            self.files_label.setText(f"ดาวน์โหลดแล้ว: {p.name}")
        self._dl_reset()

    def _on_dl_fail(self, text: str):
        self._dl_reset()
        QtWidgets.QMessageBox.warning(self, "ดาวน์โหลด YouTube", text)

    def _dl_reset(self):
        self.yt_url.setEnabled(True)
        self.chk_with_video.setEnabled(True)
        self.btn_dl.setEnabled(True)
        self.btn_dl_cancel.setEnabled(False)
        self.dl_bar.hide()
        self.dl_status.hide()
        self._dl_worker = None
        self._dl_bridge = None

    # --- A3: drag-and-drop (ไฟล์วิดีโอ/เสียง หรือโฟลเดอร์) ---
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        found: list[Path] = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                found.extend(scan_media_files(p, recursive=self.chk_recursive.isChecked()))
            elif p.is_file() and is_supported_media(p):
                found.append(p)
        if not found:
            exts = ", ".join(sorted(s.lstrip(".") for s in SUPPORTED_SUFFIXES))
            QtWidgets.QMessageBox.information(
                self, "นำเข้า",
                f"ไม่พบไฟล์วิดีโอ/เสียงที่รองรับที่ลากมา (รองรับ: {exts} และโฟลเดอร์)")
            return
        # แทนที่รายการเดิมด้วยผล drop (ชัดเจนกว่าต่อท้าย — ผู้ใช้เห็นว่าอะไรจะถูกเพิ่ม)
        self.pending = found
        self.files_label.setText(f"ลากมา: พบ {len(found)} ไฟล์")

    def _enqueue(self):
        if not self.pending:
            QtWidgets.QMessageBox.information(self, "นำเข้า", "ยังไม่ได้เลือกไฟล์")
            return
        videos = VideoRepository(self.db)
        jobs = JobRepository(self.db)
        added, skipped = 0, 0
        for p in self.pending:
            dup = videos.find_by_signature(p)
            if dup:
                # duplicate detection: ask user (AC-12)
                rc = QtWidgets.QMessageBox.question(
                    self, "พบไฟล์ซ้ำ",
                    f"'{p.name}' มีอยู่ในการระบบแล้ว (video_id={dup.video_id})\nเพิ่มซ้ำหรือไม่?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
                if rc != QtWidgets.QMessageBox.Yes:
                    skipped += 1
                    continue
                vid = dup.video_id
            else:
                vid = videos.register(p).video_id
            # บั๊ก #33: เดิม create(vid) เฉย ๆ → provider_id/model_id = NULL →
            # คอลัมน์ Provider/Model ในตาราง Queue แสดงแค่ "/" (ช่อง 5)
            jobs.create(vid, provider_id=self.cfg.provider.provider_id,
                        model_id=self.cfg.provider.model_id)
            added += 1
        self.pending = []
        self.files_label.setText("เพิ่ม job แล้ว")
        QtWidgets.QMessageBox.information(self, "นำเข้า", f"เพิ่ม {added} job (ข้าม {skipped})")
        self.job_enqueued.emit()
