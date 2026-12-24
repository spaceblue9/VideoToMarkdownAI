"""Separate owner-only key generation, issuance and renewal GUI.

Run: python -m scripts.license_owner
Never bundled into the customer application.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PySide6 import QtWidgets

from app.licensing import (
    CUSTOMER,
    DEVICE,
    PREFIX,
    PRODUCT,
    REQUEST_PREFIX,
    YEAR_MS,
    b64,
    protect,
    read_claims,
)

ROOT = Path(__file__).resolve().parents[1]


def generate_keys(directory: Path, password: str = ""):
    directory = directory.resolve(strict=True)
    if directory.is_relative_to(ROOT) or any((folder / ".git").exists() for folder in (directory, *directory.parents)):
        raise ValueError("เลือกโฟลเดอร์ส่วนตัวนอกโปรเจกต์")
    if password and len(password) < 12:
        raise ValueError("รหัสผ่านต้องมีอย่างน้อย 12 ตัว")
    private = Ed25519PrivateKey.generate()
    file = directory / ("private.pem" if password else "owner-key.dpapi")
    public_file = directory / "public.pem"
    if file.exists() or public_file.exists():
        raise ValueError("โฟลเดอร์นี้มีกุญแจแล้ว เลือกโฟลเดอร์ว่าง")
    encryption = serialization.BestAvailableEncryption(password.encode()) if password else serialization.NoEncryption()
    raw = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, encryption)
    if not password:
        raw = protect(raw, owner_entropy(file))
    public = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    with file.open("xb") as stream:
        stream.write(raw)
    with public_file.open("xb") as stream:
        stream.write(public)
    return file, public_file


def owner_entropy(file):
    return hashlib.sha256((PRODUCT + ":owner:" + os.path.normcase(str(file.resolve()))).encode()).digest()


def load_private(file: Path, password: str = ""):
    if file.stat().st_size > 16000:
        raise ValueError("ไฟล์กุญแจไม่ถูกต้อง")
    raw = file.read_bytes()
    if file.suffix == ".dpapi":
        raw = protect(raw, owner_entropy(file), decrypt=True)
        password_bytes = None
    else:
        if not raw.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"):
            raise ValueError("ใช้ private.pem ที่เข้ารหัสเท่านั้น")
        password_bytes = password.encode()
    private = serialization.load_pem_private_key(raw, password_bytes)
    if not isinstance(private, Ed25519PrivateKey):
        raise ValueError("ต้องเป็นกุญแจ Ed25519 ของ VideoToMarkdownAI")
    return private


def prepare_claims(customer, request, public_key, previous="", now=None):
    now = now if now is not None else int(time.time() * 1000)
    prefix, device = request.strip().split(".")
    if prefix != REQUEST_PREFIX or not DEVICE.fullmatch(device) or not CUSTOMER.fullmatch(customer):
        raise ValueError("ตรวจรหัสลูกค้า 3–64 ตัวและรหัสเครื่อง VMD1")
    start = now
    if previous.strip():
        old = read_claims(previous.strip(), public_key)
        if old["customer"] != customer or old["device"] != device:
            raise ValueError("รหัสเดิมเป็นของลูกค้าหรือเครื่องอื่น")
        start = max(now, old["expiresAt"])
    return {"product": PRODUCT, "customer": customer, "device": device,
            "issuedAt": now, "startsAt": start, "expiresAt": start + YEAR_MS}


def sign_claims(private, claims):
    message = PREFIX + "." + b64(json.dumps(claims, separators=(",", ":")).encode())
    return message + "." + b64(private.sign(message.encode("ascii")))


def main():
    from app.ui.theme import apply_theme

    app = QtWidgets.QApplication([])
    apply_theme(app)
    window = QtWidgets.QWidget()
    window.setWindowTitle("VideoToMarkdownAI License Manager — เจ้าของ")
    window.resize(720, 650)
    layout = QtWidgets.QFormLayout(window)
    key_path, customer, request = (QtWidgets.QLineEdit() for _ in range(3))
    password = QtWidgets.QLineEdit()
    password.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    previous, result = QtWidgets.QPlainTextEdit(), QtWidgets.QPlainTextEdit()
    result.setReadOnly(True)
    layout.addRow("กุญแจเจ้าของ:", key_path)
    choose = QtWidgets.QPushButton("เลือกกุญแจเดิม…")
    def choose_key():
        file, _ = QtWidgets.QFileDialog.getOpenFileName(window, "เลือกกุญแจเจ้าของ", "", "Owner key (*.pem *.dpapi)")
        if file:
            key_path.setText(file)
    choose.clicked.connect(choose_key)
    layout.addRow(choose)
    layout.addRow("รหัสผ่าน (เว้นว่าง = Windows ปกป้อง):", password)
    create = QtWidgets.QPushButton("สร้างกุญแจครั้งแรกในโฟลเดอร์ส่วนตัว…")
    def generate():
        directory = QtWidgets.QFileDialog.getExistingDirectory(window, "เลือกโฟลเดอร์ว่างส่วนตัวนอกโปรเจกต์")
        if not directory:
            return
        try:
            path, _ = generate_keys(Path(directory), password.text())
            key_path.setText(str(path))
            QtWidgets.QMessageBox.information(window, "กุญแจ", "สร้างกุญแจแล้ว เก็บโฟลเดอร์นี้ไว้กับเจ้าของ ห้ามส่ง private key ให้ลูกค้า")
        except Exception:
            QtWidgets.QMessageBox.warning(window, "กุญแจ", "สร้างไม่ได้: ใช้โฟลเดอร์ว่างนอกโปรเจกต์ และรหัสผ่านอย่างน้อย 12 ตัวถ้าต้องการย้ายเครื่อง")
    create.clicked.connect(generate)
    layout.addRow(create)
    layout.addRow("รหัสอ้างอิงลูกค้า (ไม่ใช้ชื่อ/อีเมล):", customer)
    layout.addRow("รหัสเครื่อง VMD1.:", request)
    layout.addRow("ต่ออายุจากรหัสเดิม (เว้นว่าง = ใหม่):", previous)
    issue = QtWidgets.QPushButton("ตรวจสรุปและออกรหัสสิทธิ์")
    def issue_token():
        try:
            private = load_private(Path(key_path.text()), password.text())
            public = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
            claims = prepare_claims(customer.text().strip(), request.text(), public, previous.toPlainText())
            expiry = datetime.fromtimestamp(claims["expiresAt"] / 1000).strftime("%d/%m/%Y %H:%M")
            reply = QtWidgets.QMessageBox.question(window, "ยืนยันออกสิทธิ์",
                f"ลูกค้า: {claims['customer']}\nเครื่อง: {claims['device']}\nหมดอายุ: {expiry}\nยืนยันออกรหัสสิทธิ์?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No)
            if reply == QtWidgets.QMessageBox.StandardButton.Yes:
                result.setPlainText(sign_claims(private, claims))
        except Exception:
            QtWidgets.QMessageBox.warning(window, "ออกสิทธิ์", "ตรวจไฟล์กุญแจ รหัสผ่าน รหัสลูกค้า/เครื่อง และรหัสต่ออายุเดิม")
    issue.clicked.connect(issue_token)
    layout.addRow(issue)
    layout.addRow("รหัสส่งลูกค้า (คัดลอกช่องนี้):", result)
    copy = QtWidgets.QPushButton("คัดลอกรหัสส่งลูกค้า")
    copy.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(result.toPlainText()))
    layout.addRow(copy)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
