"""T309: settings export/import (credentials always excluded).

กติกาความปลอดภัย:
- export ได้เฉพาะค่า non-secret (AppConfig ไม่มี key โดย design) + double-check
  สแกนชื่อ field ที่ resembling secret ก่อนเขียนไฟล์ (กัน regression)
- import ปฏิเสธไฟล์ที่มีชื่อ key resembling secret ใดๆ (กันไฟล์ที่ถูกแก้มือ/แหล่งที่มาไม่ชัด)
- API key ไม่ถูกย้ายระหว่างเครื่อง — ผู้ใช้ต้องตั้ง key ใหม่ใน vault หลัง import
  (เสมอ: มี warning ในผลลัพธ์)
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, fields
from pathlib import Path

from .config import AppConfig, ProviderConfig
from .errors import AppError

SETTINGS_FORMAT = "videomd-settings"
SETTINGS_SCHEMA_VERSION = 1

# defense-in-depth: any of these substrings in a serialized KEY name is rejected
_SECRET_KEY_MARKERS = ("api_key", "apikey", "password", "passwd", "secret", "token", "credential")

_KNOWN_PROVIDER_IDS = {"openwebui", "ollama", "lmstudio", "openrouter"}


class SettingsTransferError(AppError):
    code = "E_SETTINGS_IMPORT"
    user_message_th = "ไฟล์ตั้งค่าไม่ถูกต้อง — ตรวจสอบ-format/schema แล้วลองใหม่"


def _scan_secret_keys(obj, path: str = "$") -> str | None:
    """Return the first offending key path if a secret-like key name exists."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if any(m in kl for m in _SECRET_KEY_MARKERS):
                return f"{path}.{k}"
            found = _scan_secret_keys(v, f"{path}.{k}")
            if found:
                return found
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found = _scan_secret_keys(v, f"{path}[{i}]")
            if found:
                return found
    return None


def export_settings(cfg: AppConfig, path: str | Path) -> Path:
    """Write non-secret settings JSON (atomic). Raises SettingsTransferError if a
    secret-like key name ever appears (must never happen with current AppConfig)."""
    payload = {
        "format": SETTINGS_FORMAT,
        "schema_version": SETTINGS_SCHEMA_VERSION,
        "config": asdict(cfg),
    }
    offender = _scan_secret_keys(payload)
    if offender:
        raise SettingsTransferError(
            f"พบชื่อ field ที่คล้าย secret ใน config: {offender} — หยุด export (security policy)")
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
    return p


def import_settings(path: str | Path) -> tuple[AppConfig, list[str]]:
    """Parse + validate a settings export; returns (cfg, warnings).

    Never touches credentials. Caller decides whether/how to apply.
    """
    p = Path(path)
    if not p.exists():
        raise SettingsTransferError(f"ไม่พบไฟล์: {p}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise SettingsTransferError(f"ไฟล์ไม่ใช่ JSON ที่อ่านได้: {e}") from e
    if not isinstance(raw, dict):
        raise SettingsTransferError("โครงสร้างไฟล์ไม่ถูกต้อง (Expected object)")
    if raw.get("format") != SETTINGS_FORMAT:
        raise SettingsTransferError(
            f"ไม่ใช่ไฟล์ตั้งค่าของ VideoToMarkdownAI (format={raw.get('format')!r})")
    version = raw.get("schema_version")
    if version != SETTINGS_SCHEMA_VERSION:
        raise SettingsTransferError(
            f"schema_version ไม่รองรับ: {version!r} (รองรับ {SETTINGS_SCHEMA_VERSION})")
    cfg_data = raw.get("config")
    if not isinstance(cfg_data, dict):
        raise SettingsTransferError("ขาดส่วน 'config' ในไฟล์")

    offender = _scan_secret_keys(cfg_data)
    if offender:
        raise SettingsTransferError(
            f"ไฟล์มีชื่อ field ที่คล้าย secret: {offender} — ปฏิเสธการ import "
            "(ระบบไม่รับ key ผ่านไฟล์ — ใช้ Credential Manager)")

    warnings: list[str] = []
    known_cfg = {f.name for f in fields(AppConfig)}
    known_prov = {f.name for f in fields(ProviderConfig)}
    prov_raw = cfg_data.get("provider")
    if not isinstance(prov_raw, dict):
        raise SettingsTransferError("ขาดส่วน 'provider' ที่ถูกต้อง")
    prov = ProviderConfig(**{k: v for k, v in prov_raw.items() if k in known_prov})
    kwargs = {k: v for k, v in cfg_data.items() if k in known_cfg and k != "provider"}
    kwargs["provider"] = prov

    if prov.provider_id not in _KNOWN_PROVIDER_IDS:
        raise SettingsTransferError(
            f"provider ไม่รู้จัก: {prov.provider_id!r} "
            f"(รับ: {', '.join(sorted(_KNOWN_PROVIDER_IDS))})")
    try:
        prov.validate_for_use()  # structural + policy validation (base_url, opt-in ฯลฯ)
    except AppError as e:
        raise SettingsTransferError(f"ค่า provider ในไฟล์ไม่พร้อมใช้: {e.detail or e}") from e
    cfg = AppConfig(**kwargs)

    if prov.ca_bundle_path and not Path(prov.ca_bundle_path).exists():
        warnings.append(
            f"ca_bundle_path ชี้ไปที่ไม่มีในเครื่องนี้: {prov.ca_bundle_path} — "
            " export CA จากเครื่องต้นทางแล้ววาง path ใหม่ใน Settings")
    warnings.append(
        "API key ไม่ได้ย้ายมาด้วย (security policy) — ตั้ง key ใหม่ใน vault หลัง import "
        "(หน้าตั้งค่า AI Provider)")
    return cfg, warnings
