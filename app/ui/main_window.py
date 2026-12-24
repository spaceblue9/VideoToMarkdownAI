"""Main window — Thai UI, sidebar navigation, queue + settings + preview."""
from __future__ import annotations

import logging

from PySide6 import QtCore, QtGui, QtWidgets

from ..core.config import AppConfig
from ..providers.manager import create_provider, known_provider_ids

log = logging.getLogger(__name__)


class _PageStack(QtWidgets.QStackedWidget):
    """Only the active page determines scroll bounds, not hidden tall pages."""
    def __init__(self):
        super().__init__()
        self.layout().setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        self.currentChanged.connect(self.updateGeometry)

    def minimumSizeHint(self):
        page = self.currentWidget()
        return page.minimumSizeHint() if page else QtCore.QSize(0, 0)

    def sizeHint(self):
        page = self.currentWidget()
        return page.sizeHint() if page else QtCore.QSize(0, 0)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle("Video to Markdown AI — แปลงวิดีโอเป็น Markdown")
        self.resize(1200, 760)
        from . import theme
        from .icons import decorate_buttons, icon
        from .paper_details import PaperMark, StickerNavigation

        app = QtWidgets.QApplication.instance()
        if app is not None:
            # บั๊ก #38: ต้องตั้งบน QApplication (font + re-apply QSS ที่มี font-size)
            theme.apply_font_scale(app, self.cfg.ui_font_scale)

        container = QtWidgets.QWidget()
        self.setCentralWidget(container)
        shell = QtWidgets.QHBoxLayout(container)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # sidebar: brand header + nav (pastel panel)
        side = self.sidebar = QtWidgets.QWidget()
        side.setObjectName("sidepanel")
        side.setFixedWidth(244)
        slay = QtWidgets.QVBoxLayout(side)
        slay.setContentsMargins(18, 24, 18, 20)
        slay.setSpacing(2)
        slay.addWidget(PaperMark())
        slay.addSpacing(9)
        brand = QtWidgets.QLabel("Video to Markdown")
        brand.setObjectName("brandTitle")
        sub = QtWidgets.QLabel("แปลงวิดีโอเป็น Markdown")
        sub.setObjectName("brandSub")
        slay.addWidget(brand)
        slay.addWidget(sub)
        slay.addSpacing(12)
        caption = QtWidgets.QLabel("สมุดของฉัน")
        caption.setObjectName("navCaption")
        slay.addWidget(caption)

        self.nav = QtWidgets.QListWidget()
        self.nav.setObjectName("sidenav")
        self.nav.setItemDelegate(StickerNavigation(self.nav))
        self.nav.setMouseTracking(True)
        self.nav.setFrameShape(QtWidgets.QFrame.NoFrame)
        for label, english in (("นำเข้า", "Import"), ("อัดเสียง", "Record"),
                               ("คิวงาน", "Queue"), ("อ่านเอกสาร", "Completed"),
                               ("ตั้งค่า", "Settings"), ("เกี่ยวกับ", "About")):
            li = QtWidgets.QListWidgetItem(label)
            li.setToolTip(f"{label} ({english})")
            self.nav.addItem(li)
        self.nav.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        slay.addWidget(self.nav, 1)
        note = QtWidgets.QLabel("เก็บเสียงไว้ใกล้ตัว\nถอดเสียงภายในเครื่องของคุณ")
        note.setObjectName("sidebarNote")
        slay.addWidget(note)
        shell.addWidget(side)

        workspace = QtWidgets.QWidget()
        workspace_layout = QtWidgets.QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)
        self.workspace_header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self.workspace_header)
        header_layout.setContentsMargins(16, 6, 16, 0)
        self.btn_sidebar = QtWidgets.QToolButton()
        self.btn_sidebar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_sidebar.setIcon(icon("queue"))
        self.btn_sidebar.setCheckable(True)
        self.btn_sidebar.setChecked(True)
        header_layout.addWidget(self.btn_sidebar)
        header_layout.addStretch(1)
        workspace_layout.addWidget(self.workspace_header)
        # Long/large-font pages scroll inside this viewport instead of growing
        # the native maximized window and pushing its status bar off screen.
        self.content_scroll = QtWidgets.QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.stack = _PageStack()
        self.content_scroll.setWidget(self.stack)
        workspace_layout.addWidget(self.content_scroll, 1)
        shell.addWidget(workspace, 1)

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
        decorate_buttons(self)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        # wire: import finished -> refresh queue
        self.import_page.job_enqueued.connect(self._on_job_enqueued)
        self.queue_page.open_output.connect(self._on_open_output)
        self.queue_page.open_video.connect(self._on_open_video)

        self.statusBar().showMessage("พร้อม — STT ทำงาน local; การสรุปผ่าน provider ที่ตั้งค่าไว้")
        self.statusBar().setSizeGripEnabled(False)
        self.btn_sidebar.toggled.connect(self._set_sidebar_visible)
        self.sidebar_shortcut = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+B"), self)
        self.sidebar_shortcut.activated.connect(self.btn_sidebar.toggle)
        self._set_sidebar_visible(True)
        self.btn_license = QtWidgets.QToolButton()
        self.btn_license.clicked.connect(self._show_license)
        header_layout.addWidget(self.btn_license)
        self._license_timer = QtCore.QTimer(self)
        self._license_timer.timeout.connect(self._refresh_license)
        self._license_timer.start(30_000)
        self._refresh_license()

    def _show_license(self):
        from .license_dialog import LicenseDialog

        LicenseDialog(self).exec()
        self._refresh_license()

    def _refresh_license(self):
        from ..licensing import service

        status = service().status()
        if status.mode == "development":
            self.btn_license.setText("รุ่นเจ้าของ · พร้อมใช้งาน")
        else:
            self.btn_license.setText("สิทธิ์ใช้งาน" if status.active else "สิทธิ์ใช้งาน · เปิดใช้ / ต่ออายุ")
        self.btn_license.setToolTip(status.message)
        self.preview_page.editor.setReadOnly(not status.active)

    def _set_sidebar_visible(self, visible: bool):
        self.sidebar.setVisible(visible)
        self.centralWidget().layout().activate()
        action = "ซ่อนเมนู" if visible else "แสดงเมนู"
        self.btn_sidebar.setText(action)
        self.btn_sidebar.setToolTip(f"{action}ด้านข้าง (Ctrl+B)")
        self.btn_sidebar.setAccessibleName(f"{action}ด้านข้าง")

    def _make_about(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(10)
        h1 = QtWidgets.QLabel("Video to Markdown AI")
        h1.setObjectName("h1")
        sub = QtWidgets.QLabel("แปลงวิดีโอ/เสียงเป็น Markdown สรุปภาษาไทย พร้อม timestamp ที่เปิดวิดีโอได้")
        sub.setObjectName("hint")
        sub.setWordWrap(True)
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
        ver = QtWidgets.QLabel("version 0.1.1")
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
        self.nav.setCurrentRow(self.stack.indexOf(self.queue_page))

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
