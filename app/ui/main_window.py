"""Main window — Thai UI, sidebar navigation, queue + settings + preview."""
from __future__ import annotations

import logging

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..providers.manager import create_provider, known_provider_ids

log = logging.getLogger(__name__)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle("Video to Markdown AI — แปลงวิดีโอเป็น Markdown")
        self.resize(1200, 760)
        from . import theme

        app = QtWidgets.QApplication.instance()
        if app is not None:
            # บั๊ก #38: ต้องตั้งบน QApplication (font + re-apply QSS ที่มี font-size)
            theme.apply_font_scale(app, self.cfg.ui_font_scale)

        splitter = QtWidgets.QSplitter(self)
        splitter.setHandleWidth(6)
        self.setCentralWidget(splitter)

        # sidebar: brand header + nav (pastel panel)
        side = QtWidgets.QWidget()
        side.setObjectName("sidepanel")
        side.setMaximumWidth(230)
        side.setMinimumWidth(200)
        slay = QtWidgets.QVBoxLayout(side)
        slay.setContentsMargins(14, 18, 14, 14)
        slay.setSpacing(2)
        brand = QtWidgets.QLabel("Video to Markdown AI")
        brand.setObjectName("brandTitle")
        sub = QtWidgets.QLabel("แปลงวิดีโอเป็น Markdown")
        sub.setObjectName("brandSub")
        slay.addWidget(brand)
        slay.addWidget(sub)
        slay.addSpacing(14)

        self.nav = QtWidgets.QListWidget()
        self.nav.setObjectName("sidenav")
        self.nav.setFrameShape(QtWidgets.QFrame.NoFrame)
        for item in ("Import", "Record", "Queue", "Completed", "Settings", "About"):
            li = QtWidgets.QListWidgetItem(item)
            self.nav.addItem(li)
        slay.addWidget(self.nav, 1)
        splitter.addWidget(side)

        self.stack = QtWidgets.QStackedWidget()
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(1, 1)

        from .import_dialog import ImportPage
        from .markdown_preview import PreviewPage
        from .provider_settings import ProviderSettingsPage
        from .queue_view import QueuePage
        from .record_page import RecordPage

        self.import_page = ImportPage(cfg)
        self.record_page = RecordPage(cfg)
        self.queue_page = QueuePage(cfg)
        self.preview_page = PreviewPage(cfg)
        self.settings_page = ProviderSettingsPage(cfg)
        self.about_page = self._make_about()

        for page in (self.import_page, self.record_page, self.queue_page, self.preview_page,
                     self.settings_page, self.about_page):
            self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        # wire: import finished -> refresh queue
        self.import_page.job_enqueued.connect(self._on_job_enqueued)
        self.queue_page.open_output.connect(self._on_open_output)
        self.queue_page.open_video.connect(self._on_open_video)

        self.statusBar().showMessage("พร้อม — STT ทำงาน local; การสรุปผ่าน provider ที่ตั้งค่าไว้")

    def _make_about(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(10)
        h1 = QtWidgets.QLabel("Video to Markdown AI")
        h1.setObjectName("h1")
        sub = QtWidgets.QLabel("แปลงวิดีโอ/เสียงเป็น Markdown สรุปภาษาไทย พร้อม timestamp ที่เปิดวิดีโอได้")
        sub.setObjectName("hint")
        lay.addWidget(h1)
        lay.addWidget(sub)
        lay.addSpacing(8)

        # การ์ดข้อมูลผู้พัฒนา + หลักการออกแบบ
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        clay = QtWidgets.QVBoxLayout(card)
        clay.setContentsMargins(20, 16, 20, 16)
        clay.setSpacing(6)
        dev = QtWidgets.QLabel("ผู้พัฒนา  นายศราวุฒิ สิทธารถ")
        dev.setObjectName("devName")
        ver = QtWidgets.QLabel("version 0.1.0")
        ver.setObjectName("hint")
        feat = QtWidgets.QLabel(
            "local-first: ถอดเสียงด้วย faster-whisper ในเครื่อง; "
            "สรุปผ่าน AI provider ที่ผู้ใช้กำหนด (ค่าเริ่มต้น local, ไม่มี cloud fallback อัตโนมัติ)")
        feat.setWordWrap(True)
        clay.addWidget(dev)
        clay.addWidget(ver)
        clay.addWidget(feat)
        lay.addWidget(card)
        lay.addSpacing(6)

        # T504: protocol registration (useful for portable runs without installer)
        from ..player.installer_registration import read_registration, register, unregister

        box = QtWidgets.QGroupBox("เปิดลิงก์ videomd:// จากไฟล์ Markdown (HKCU)")
        blay = QtWidgets.QVBoxLayout(box)
        hint = QtWidgets.QLabel(
            "videomd:// คือ \"ที่อยู่\" พิเศษของแอปนี้เอง (เหมือน https:// ของเว็บ) — "
            "เมื่อลงทะเบียนแล้ว ลิงก์เวลาในไฟล์ Markdown (เช่น ▶ 01:23 — บทที่ 1) "
            "จะคลิกแล้วเปิดวิดีโอที่วินาทีนั้นได้ทันที\n"
            "ไม่ต้องกดอะไรถ้าสถานะเป็น \"ลงทะเบียนแล้ว\" อยู่แล้ว — "
            "กด Register ซ้ำเมื่อเปลี่ยนเครื่อง/ย้ายโฟลเดอร์แอป เพื่อให้ command ชี้ตำแหน่งปัจจุบัน")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        blay.addWidget(hint)
        self.proto_status = QtWidgets.QLabel()
        self.proto_status.setWordWrap(True)
        blay.addWidget(self.proto_status)
        row = QtWidgets.QHBoxLayout()
        btn_reg = QtWidgets.QPushButton("Register")
        btn_unreg = QtWidgets.QPushButton("Unregister")
        row.addWidget(btn_reg)
        row.addWidget(btn_unreg)
        row.addStretch(1)
        blay.addLayout(row)

        def refresh():
            reg = read_registration()
            if reg is None:
                self.proto_status.setText("สถานะ: ยังไม่ได้ลงทะเบียน")
            else:
                self.proto_status.setText(f"สถานะ: ลงทะเบียนแล้ว\ncommand = {reg.get('command')}")

        @QtCore.Slot()
        def do_register():
            try:
                info = register()
            except OSError as e:
                QtWidgets.QMessageBox.critical(self, "Register", f"ลงทะเบียนไม่สำเร็จ: {e}")
                return
            self.proto_status.setText(f"สถานะ: ลงทะเบียนแล้ว\ncommand = {info.get('command')}")

        @QtCore.Slot()
        def do_unregister():
            if not unregister():
                QtWidgets.QMessageBox.information(
                    self, "Unregister", "ไม่ได้ลงทะเบียนโดยโปรแกรมนี้ — ไม่มีการลบ")
                return
            self.proto_status.setText("สถานะ: ยังไม่ได้ลงทะเบียน")

        btn_reg.clicked.connect(do_register)
        btn_unreg.clicked.connect(do_unregister)
        refresh()
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    @QtCore.Slot()
    def _on_job_enqueued(self):
        self.queue_page.refresh()
        self.nav.setCurrentRow(1)

    @QtCore.Slot(str)
    def _on_open_output(self, path: str):
        # บั๊ก #28 (manual check 2026-12-14 — T114): เดิม open_output เชื่อมตรงเข้า
        # preview_page.load_file เท่านั้น — ไฟล์ถูกโหลดเข้า stack แต่ nav ไม่เปลี่ยน
        # (previewpage อยู่ใต้ "Completed") → ผู้ใช้เห็น "ไม่มีอะไรเกิดขึ้น"
        # → โหลดแล้วสลับ nav ไปหน้า preview ด้วย
        self.preview_page.load_file(path)
        self.nav.setCurrentRow(self.stack.indexOf(self.preview_page))

    @QtCore.Slot(str)
    def _on_open_video(self, video_id: str):
        from ..player.open_url import handle_open_url

        rc = handle_open_url(f"videomd://open?id={video_id}&t=0", self.cfg, gui=True)
        if rc != 0:
            QtWidgets.QMessageBox.warning(
                self, "เปิดวิดีโอ", f"เปิดวิดีโอไม่สำเร็จ (code {rc}) — ดูรายละเอียดใน log"
            )


class ProviderSettingsPageBridge:
    """Re-exported for tests."""

    @staticmethod
    def build_provider(cfg: AppConfig):
        return create_provider(cfg.provider)

    @staticmethod
    def provider_ids():
        return known_provider_ids()
