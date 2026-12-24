"""Customer activation dialog; no issuer/private-key operations."""
from datetime import datetime

from PySide6 import QtWidgets

from ..licensing import service


class LicenseDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("สิทธิ์ใช้งาน Video to Markdown AI")
        self.resize(640, 430)
        self.license = service()
        layout = QtWidgets.QVBoxLayout(self)
        self.status_label = QtWidgets.QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.help_label = QtWidgets.QLabel()
        self.help_label.setWordWrap(True)
        layout.addWidget(self.help_label)
        self.request = QtWidgets.QLineEdit()
        self.request.setReadOnly(True)
        self.request.setPlaceholderText("กดแสดงรหัสเครื่อง")
        layout.addWidget(self.request)
        self.request_button = QtWidgets.QPushButton("แสดงและคัดลอกรหัสเครื่อง")
        self.request_button.clicked.connect(self.copy_request)
        layout.addWidget(self.request_button)
        self.token = QtWidgets.QPlainTextEdit()
        self.token.setPlaceholderText("วางรหัส VML1. ที่ได้รับจากเจ้าของ")
        layout.addWidget(self.token)
        self.activate_button = QtWidgets.QPushButton("ยืนยันเปิดใช้ / ต่ออายุ")
        self.activate_button.setObjectName("primary")
        self.activate_button.clicked.connect(self.activate)
        layout.addWidget(self.activate_button)
        self.close_button = QtWidgets.QPushButton("กลับไปใช้งาน")
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button)
        self.refresh()

    def _can_activate(self):
        return not self.license.development and bool(self.license.public_key)

    def refresh(self):
        status = self.license.status()
        for widget in (self.request, self.request_button, self.token, self.activate_button):
            widget.setVisible(self._can_activate())
            widget.setEnabled(self._can_activate())
        if self.license.development:
            self.setWindowTitle("รุ่นเจ้าของ — Video to Markdown AI")
            self.status_label.setText("รุ่นเจ้าของ · พร้อมใช้งาน\nไม่ต้องเปิดใช้สิทธิ์ และไม่มีวันหมดอายุ")
            self.help_label.setText(
                "ใช้โปรแกรมได้ทันที โดยไม่ต้องขอรหัสเครื่อง\n\n"
                "หากต้องการออกสิทธิ์ให้ลูกค้า:\n"
                "1. สร้างกุญแจด้วย License Manager\n"
                "2. ใช้ public.pem สร้างตัวติดตั้งรุ่นลูกค้า\n"
                "ลูกค้าจึงจะขอรหัสเครื่องและเปิดใช้สิทธิ์ 365 วันได้")
            self.resize(640, 280)
            return
        if not self.license.public_key:
            self.status_label.setText(status.message)
            self.help_label.setText("กรุณาขอตัวติดตั้งรุ่นลูกค้าที่พร้อมใช้งานจากผู้พัฒนา\nยังเปิดอ่านเอกสารเดิมได้")
            self.close_button.setText("อ่านเอกสารเดิม")
            self.resize(640, 220)
            return
        self.help_label.setText("1. คัดลอกรหัสเครื่องส่งให้เจ้าของ\n2. วางรหัสสิทธิ์ที่ได้รับ แล้วยืนยันเปิดใช้\nสิทธิ์ 365 วัน — หมดอายุยังอ่าน/ส่งออกเอกสารเดิมได้")
        self.close_button.setText("กลับไปใช้งาน" if status.active else "อ่านเอกสารเดิม / ปิดหน้าต่างนี้")
        expiry = datetime.fromtimestamp(status.expires_at / 1000).strftime("%d/%m/%Y %H:%M") if status.expires_at else "-"
        self.status_label.setText(f"{status.message}\nรหัสลูกค้า: {status.customer or '-'}\nหมดอายุ: {expiry}")

    def copy_request(self):
        if not self._can_activate():
            return
        try:
            code = self.license.request_code()
            self.request.setText(code)
            QtWidgets.QApplication.clipboard().setText(code)
        except Exception:
            QtWidgets.QMessageBox.warning(self, "สิทธิ์ใช้งาน", "สร้างรหัสเครื่องไม่ได้ กรุณาลองใหม่หรือติดต่อผู้พัฒนา")

    def activate(self):
        if not self._can_activate():
            return
        try:
            self.license.activate(self.token.toPlainText())
            self.token.clear()
            self.refresh()
            QtWidgets.QMessageBox.information(self, "สิทธิ์ใช้งาน", "เปิดใช้สิทธิ์แล้ว ใช้งานต่อได้ทันที")
        except Exception:
            QtWidgets.QMessageBox.warning(self, "สิทธิ์ใช้งาน", "รหัสใช้ไม่ได้/หมดอายุ/สั้นกว่าสิทธิ์เดิม กรุณาติดต่อผู้ออกสิทธิ์")
