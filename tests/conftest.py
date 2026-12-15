"""Shared fixtures — temp DB, temp config, synthetic video paths."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


@pytest.fixture(autouse=True)
def _isolate_appdata(tmp_path, monkeypatch):
    """บั๊ก #40 (manual check 2026-12-15): ทุกเทสต์ต้องไม่แตะ
    %LOCALAPPDATA%\\VideoToMarkdownAI จริงเด็ดขาด

    เดิมมีเฉพาะ fixture `cfg` ที่ isolate LOCALAPPDATA → เทสต์ที่กด save
    (เช่น test_profile_survives_save_and_reload ใน test_provider_settings)
    เขียนทับ config.json จริงของผู้ใช้ทุกครั้งที่รัน pytest — ต้นเหตุอาการ
    "config หายทุกทีปรับโปรแกรม" เพราะ pipeline ships รัน pytest ทุกครั้ง
    """
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata_isolated"))


@pytest.fixture
def sample_video() -> Path:
    return FIXTURES / "sample_tone_6s.mp4"


@pytest.fixture
def noaudio_video() -> Path:
    return FIXTURES / "sample_noaudio_3s.mp4"


@pytest.fixture
def db(tmp_path):
    from app.storage.db import Database

    d = Database(tmp_path / "test.db")
    yield d
    d.close()


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    from app.core.config import AppConfig, ProviderConfig

    c = AppConfig(
        output_dir=str(tmp_path / "out"),
        stt_model=str(ROOT / "tools" / "models" / "faster-whisper-small"),
        provider=ProviderConfig(provider_id="mock", model_id="mock-model"),
    )
    # force app data dir into tmp for config save/load tests
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    return c


@pytest.fixture
def ffmpeg_paths():
    ff = ROOT / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    fp = ROOT / "tools" / "ffmpeg" / "bin" / "ffprobe.exe"
    if not ff.exists() or not fp.exists():
        pytest.skip("FFmpeg binaries not provisioned (run scripts/fetch_binaries.ps1)")
    return str(ff), str(fp)
