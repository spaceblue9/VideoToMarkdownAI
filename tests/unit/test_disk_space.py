"""T310: disk-space guard unit tests (ensure_disk_space)."""
from __future__ import annotations

import shutil
from types import SimpleNamespace

import pytest

from app.core.errors import DiskFull
from app.media.ffmpeg import ensure_disk_space


def test_passes_when_enough_free_space(tmp_path):
    # real disk_usage; 1KB requirement must always pass on any sane volume
    ensure_disk_space(tmp_path, 1024)


def test_raises_disk_full_when_insufficient(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "disk_usage",
                        lambda p: SimpleNamespace(total=100, used=99, free=100))
    with pytest.raises(DiskFull) as ei:
        ensure_disk_space(tmp_path, 10**9)
    assert ei.value.code == "E_DISK_FULL"


def test_oserror_during_check_becomes_disk_full(tmp_path, monkeypatch):
    def boom(p):
        raise OSError("access denied")

    monkeypatch.setattr(shutil, "disk_usage", boom)
    with pytest.raises(DiskFull):
        ensure_disk_space(tmp_path, 1)


def test_nonexistent_target_walks_up_to_existing_ancestor(tmp_path, monkeypatch):
    calls = []

    def fake_usage(p):
        calls.append(p)
        return SimpleNamespace(total=10**12, used=0, free=10**12)

    monkeypatch.setattr(shutil, "disk_usage", fake_usage)
    deep = tmp_path / "no" / "such" / "dir"
    ensure_disk_space(deep, 1024)  # must not raise FileNotFoundError
    assert calls, "disk_usage must be called on an existing ancestor"
