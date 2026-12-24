"""Offline, product-specific licensing. Customer builds embed a public key only."""
from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from filelock import FileLock

from .core.config import app_data_dir
from .core.errors import AppError

PRODUCT = "video-to-markdown-ai"
PREFIX = "VML1"
REQUEST_PREFIX = "VMD1"
YEAR_MS = 365 * 24 * 60 * 60 * 1000
DEVICE = re.compile(r"[a-f0-9]{64}\Z")
CUSTOMER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,63}\Z")


class LicenseError(AppError):
    code = "E_LICENSE"
    user_message_th = "กรุณาเปิดใช้สิทธิ์หรือต่ออายุก่อนทำงานใหม่ (ยังอ่านเอกสารเดิมได้)"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def unb64(value: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid encoding")
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


def _unique_json(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate field")
        result[name] = value
    return result


def read_claims(token: str, public_key: bytes) -> dict:
    if len(token) > 4096:
        raise ValueError("Invalid license")
    prefix, payload, signature = token.split(".")
    if prefix != PREFIX or len(payload) > 3000 or len(signature) != 86:
        raise ValueError("Invalid license")
    key = load_pem_public_key(public_key)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Expected Ed25519 public key")
    key.verify(unb64(signature), f"{prefix}.{payload}".encode("ascii"))
    value = json.loads(unb64(payload), object_pairs_hook=_unique_json)
    required = {"product", "customer", "device", "issuedAt", "expiresAt"}
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - required - {"startsAt"}:
        raise ValueError("Invalid claims")
    if (value["product"] != PRODUCT or not isinstance(value["customer"], str)
            or not CUSTOMER.fullmatch(value["customer"]) or not isinstance(value["device"], str)
            or not DEVICE.fullmatch(value["device"])):
        raise ValueError("Invalid product/customer/device")
    for field in ("issuedAt", "expiresAt", "startsAt"):
        if field in value and (type(value[field]) is not int or not 0 < value[field] < 253402300799000):
            raise ValueError("Invalid time")
    start = value.get("startsAt", value["issuedAt"])
    if start < value["issuedAt"] or value["expiresAt"] - start != YEAR_MS:
        raise ValueError("Invalid term")
    return value


@dataclass(frozen=True)
class LicenseStatus:
    mode: str
    message: str
    expires_at: int | None = None
    customer: str = ""

    @property
    def active(self) -> bool:
        return self.mode in ("development", "active")


def verify_license(token: str, device: str, public_key: bytes, now: int) -> LicenseStatus:
    try:
        claims = read_claims(token, public_key)
        if claims["device"] != device:
            raise ValueError("Different profile")
        if now < claims["issuedAt"] - 300_000:
            return LicenseStatus("locked", "ตรวจวันและเวลาในเครื่อง: ยังไม่ถึงวันออกสิทธิ์")
        expired = now >= claims["expiresAt"]
        return LicenseStatus("expired" if expired else "active",
                             "สิทธิ์หมดอายุ ยังอ่านและส่งออกเอกสารเดิมได้" if expired else "สิทธิ์ใช้งานปกติ",
                             claims["expiresAt"], claims["customer"])
    except (ValueError, TypeError, KeyError, UnicodeError, InvalidSignature):
        return LicenseStatus("locked", "รหัสสิทธิ์ไม่ถูกต้องหรือออกให้เครื่อง/โปรไฟล์อื่น")


def protect(data: bytes, entropy: bytes, *, decrypt: bool = False) -> bytes:
    """Windows DPAPI current-user protection, with profile-specific entropy."""
    if sys.platform != "win32":
        raise LicenseError("รองรับการเก็บสิทธิ์อย่างปลอดภัยบน Windows เท่านั้น")

    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    def blob(value):
        buf = ctypes.create_string_buffer(value)
        return Blob(len(value), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))), buf

    source, source_buffer = blob(data)
    salt, salt_buffer = blob(entropy)
    output = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    free = ctypes.WinDLL("kernel32", use_last_error=True).LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p if decrypt else ctypes.c_wchar_p,
                   ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(Blob)]
    fn.restype = ctypes.c_int
    if not fn(ctypes.byref(source), None if decrypt else PRODUCT, ctypes.byref(salt), None, None, 1,
              ctypes.byref(output)):
        raise LicenseError("Windows อ่าน/เก็บสิทธิ์ไม่ได้ กรุณาใช้บัญชีและโปรไฟล์เดิม")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        free(ctypes.cast(output.data, ctypes.c_void_p))


class LicenseService:
    def __init__(self, path: Path, public_key: bytes = b"", *, development=False, clock=None, cipher=protect):
        self.path, self.public_key, self.development = path, public_key, development
        self.clock = clock or (lambda: int(time.time() * 1000))
        self.cipher = cipher
        self.entropy = hashlib.sha256((PRODUCT + ":" + os.path.normcase(str(path.resolve()))).encode()).digest()

    def _read(self):
        if not self.path.exists():
            return None
        if self.path.stat().st_size > 16000:
            raise ValueError("Invalid storage")
        record = json.loads(self.path.read_bytes())
        if set(record) != {"version", "sealed"} or record["version"] != 1:
            raise ValueError("Invalid storage")
        plain = self.cipher(unb64(record["sealed"]), self.entropy, decrypt=True)
        value = json.loads(plain, object_pairs_hook=_unique_json)
        if (set(value) != {"identity", "token"} or not isinstance(value["identity"], str)
                or not DEVICE.fullmatch(value["identity"]) or not isinstance(value["token"], str)):
            raise ValueError("Invalid storage")
        return value

    def _write(self, record):
        sealed = self.cipher(json.dumps(record).encode(), self.entropy)
        fd, name = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "sealed": b64(sealed)}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            Path(name).unlink(missing_ok=True)

    @staticmethod
    def _device(record):
        return hashlib.sha256((PRODUCT + ":" + record["identity"]).encode()).hexdigest()

    def status(self):
        if self.development:
            return LicenseStatus("development", "รุ่นเจ้าของ/พัฒนา — ไม่บังคับสิทธิ์")
        if not self.public_key:
            return LicenseStatus("locked", "ตัวติดตั้งยังไม่มีกุญแจสาธารณะ กรุณาติดต่อผู้พัฒนา")
        try:
            record = self._read()
            return (verify_license(record["token"], self._device(record), self.public_key, self.clock())
                    if record and record["token"] else LicenseStatus("locked", "กรุณาเปิดใช้สิทธิ์"))
        except (OSError, ValueError, TypeError, KeyError, LicenseError):
            return LicenseStatus("locked", "อ่านสิทธิ์ในโปรไฟล์นี้ไม่ได้ กรุณาติดต่อผู้ออกสิทธิ์")

    def request_code(self):
        if self.development or not self.public_key:
            raise LicenseError("สร้างรหัสเครื่องจากแอปลูกค้าที่ฝังกุญแจแล้วเท่านั้น")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.path) + ".lock", timeout=5):
            try:
                record = self._read()
                if record is None:
                    record = {"identity": secrets.token_hex(32), "token": ""}
                    self._write(record)
                return REQUEST_PREFIX + "." + self._device(record)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise LicenseError("อ่านรหัสเครื่องไม่ได้ กรุณาใช้โปรไฟล์เดิมหรือติดต่อเจ้าของ") from exc

    def activate(self, token):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.path) + ".lock", timeout=5):
            try:
                record = self._read()
                if record is None:
                    raise ValueError("Request first")
                status = verify_license(token.strip(), self._device(record), self.public_key, self.clock())
                current = self.status()
                if not status.active or current.expires_at and status.expires_at < current.expires_at:
                    raise ValueError("Invalid or shorter license")
                self._write({**record, "token": token.strip()})
                return status
            except (ValueError, TypeError, OSError, KeyError) as exc:
                raise LicenseError("เปิดสิทธิ์ไม่ได้: สร้างรหัสเครื่องก่อน และใช้รหัสที่ถูกต้อง/ไม่สั้นกว่าสิทธิ์เดิม") from exc


_mode, _public_key = None, b""


def configure(mode: str, public_key: bytes):
    """Called once by the build-generated entry point, never from config/env."""
    global _mode, _public_key
    if _mode is not None or mode not in ("customer", "development"):
        raise RuntimeError("License bootstrap already configured or invalid")
    if mode == "customer":
        key = load_pem_public_key(public_key)
        if not isinstance(key, Ed25519PublicKey):
            raise ValueError("Expected Ed25519 public key")
    _mode, _public_key = mode, public_key


def service():
    development = _mode == "development" or _mode is None and not getattr(sys, "frozen", False)
    return LicenseService(app_data_dir() / "license.json", _public_key, development=development)


def require_active():
    status = service().status()
    if not status.active:
        raise LicenseError(user_message_th=status.message)


def ui_require_active(parent):
    from PySide6 import QtWidgets

    try:
        require_active()
        return True
    except LicenseError as exc:
        QtWidgets.QMessageBox.information(parent, "สิทธิ์ใช้งาน", exc.user_message_th)
        return False
