"""Import page — เลือกไฟล์/โฟลเดอร์, สร้าง job, เริ่ม queue worker."""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..media.formats import SUPPORT_FILTER, SUPPORTED_SUFFIXES, is_supported_media, scan_media_files
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from ..storage.video_repository import VideoRepository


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
