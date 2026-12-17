"""บั๊ก #32 — Silero VAD asset ต้องถูก bundle เข้า exe + selftest ต้องเป็น gate.

incident 2026-12-14 (exe ที่ติดตั้งจริง): job STT ล้มทุกตัว
`ONNXRuntimeError: NO_SUCHFILE: ..._internal\\faster_whisper\\assets\\silero_vad_v6.onnx`
— faster-whisper 1.2.1 resolve asset ผ่าน `get_assets_path()` = pkg dir + "assets"
ซึ่งใน frozen exe ชี้ `_internal/faster_whisper/assets` แต่ PyInstaller ไม่เก็บ
`.onnx` data files ให้เอง (ไม่มี hook ของ faster_whisper) → โฟลเดอร์นั้นไม่มีอยู่

แก้ 2 ชั้น:
1. `build_windows.ps1` เพิ่ม `--collect-data faster_whisper` (bundle asset จริง)
2. `_run_selftest()` ตรวจ `silero_vad_v6.onnx` — ขาด = FAIL → build gate จับก่อนติดตั้ง

เทสต์นี้พิสูจน์ gate ทั้งสองทาง (มี asset = rc 0 / ไม่มี = rc 1) โดย monkeypatch
`get_assets_path` (selftest import ตอน runtime → patch มีผล) + guard ข้อความในสคริปต์ build
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_selftest_fails_when_vad_asset_missing(monkeypatch, tmp_path):
    """ไม่มี silero_vad_v6.onnx ใน assets path → selftest ต้อง exit 1 (build gate)."""
    import faster_whisper.utils

    monkeypatch.setattr(faster_whisper.utils, "get_assets_path", lambda: str(tmp_path))
    from app.main import _run_selftest

    assert _run_selftest() == 1, "selftest ต้อง FAIL เมื่อขาด VAD asset (บั๊ก #32 comeback)"


def test_selftest_passes_with_vad_asset_present(monkeypatch, tmp_path):
    """มี asset จริง → selftest ต้อง exit 0 (พิสูจน์ check ไม่ false-fail)."""
    import faster_whisper.utils

    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "silero_vad_v6.onnx").write_bytes(b"\x00fake")
    monkeypatch.setattr(faster_whisper.utils, "get_assets_path", lambda: str(assets))
    from app.main import _run_selftest

    assert _run_selftest() == 0


def test_build_script_collects_faster_whisper_data():
    """build script ต้องมี --collect-data faster_whisper (กันลบโดยไม่ได้ตั้งใจ)."""
    text = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="ascii")
    assert re.search(r'"--collect-data",\s*"faster_whisper"', text), (
        "build_windows.ps1 ขาด --collect-data faster_whisper → "
        "exe ที่ build จะไม่มี silero_vad_v6.onnx (บั๊ก #32)")


def test_selftest_rejects_incompatible_audio_decoder(monkeypatch):
    """#53: imports succeed with PyAV 19 but decoding fails; release gate must catch it."""
    import faster_whisper.audio

    from app.main import _run_selftest

    def incompatible(*args, **kwargs):
        raise TypeError("open() got an unexpected keyword argument 'metadata_errors'")

    monkeypatch.setattr(faster_whisper.audio, "decode_audio", incompatible)
    assert _run_selftest() == 1
