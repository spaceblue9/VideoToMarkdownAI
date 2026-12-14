"""T501: resource_root() resolves dev checkout vs PyInstaller frozen layout."""
from __future__ import annotations

import sys

import pytest

from app.core.config import _find_in_tools
from app.core.paths import resource_root
from app.export.template_loader import default_template_dir
from app.transcription.whisper_engine import resolve_local_model


@pytest.fixture
def frozen(monkeypatch, tmp_path):
    """Pretend we are a PyInstaller onedir exe with _MEIPASS=tmp_path."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    return tmp_path


def test_dev_root_is_repo_root():
    root = resource_root()
    assert (root / "app" / "core" / "paths.py").exists()
    assert (root / "templates").is_dir()


def test_frozen_root_is_meipass(frozen, monkeypatch):
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(frozen), raising=False)
    assert resource_root() == frozen


def test_frozen_without_meipass_falls_back_to_exe_dir(frozen, monkeypatch):
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(frozen / "videomd.exe"))
    assert resource_root() == frozen


def test_template_dir_follows_frozen(frozen, monkeypatch):
    monkeypatch.setattr(sys, "_MEIPASS", str(frozen), raising=False)
    assert default_template_dir() == frozen / "templates"


def test_find_in_tools_follows_frozen(frozen, monkeypatch):
    bin_dir = frozen / "tools" / "ffmpeg" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "ffmpeg.exe").write_bytes(b"x")
    monkeypatch.setattr(sys, "_MEIPASS", str(frozen), raising=False)
    assert _find_in_tools() == str(bin_dir / "ffmpeg.exe")
    assert _find_in_tools(probe=True) == ""  # ffprobe not bundled -> empty


def test_resolve_local_model_follows_frozen(frozen, monkeypatch):
    model_dir = frozen / "tools" / "models" / "faster-whisper-small"
    model_dir.mkdir(parents=True)
    monkeypatch.setattr(sys, "_MEIPASS", str(frozen), raising=False)
    assert resolve_local_model("small") == str(model_dir)
    assert resolve_local_model("large-v3") == "large-v3"  # missing -> passthrough
