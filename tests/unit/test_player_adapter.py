"""mpv/VLC adapter tests — argv construction + real subprocess launch.

No mpv/VLC install needed: we capture the command list for argv assertions,
and prove the real Popen path with a fake 'mpv.exe' (a copy of cmd.exe).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.errors import PlayerLaunchFailed, PlayerNotFound
from app.player import mpv_adapter


@pytest.fixture
def fake_mpv(tmp_path):
    if sys.platform != "win32":
        pytest.skip("fake mpv.exe copy is a Windows-only trick")
    src = Path(r"C:\Windows\System32\cmd.exe")
    if not src.exists():
        pytest.skip("cmd.exe not found")
    dst = tmp_path / "mpv.exe"
    shutil.copy(src, dst)
    return str(dst)


def make_video(tmp_path) -> Path:
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x" * 10)
    return v


# --- find_player ---

def test_find_player_configured_mpv(tmp_path):
    p = tmp_path / "my-mpv.exe"
    p.write_bytes(b"x")
    assert mpv_adapter.find_player(str(p)) == ("mpv", str(p))


def test_find_player_configured_vlc(tmp_path):
    p = tmp_path / "vlc.exe"
    p.write_bytes(b"x")
    assert mpv_adapter.find_player(str(p)) == ("vlc", str(p))


def test_find_player_configured_other_raises(tmp_path):
    p = tmp_path / "foobar.exe"
    p.write_bytes(b"x")
    with pytest.raises(PlayerNotFound):
        mpv_adapter.find_player(str(p))


def test_find_player_none_available(monkeypatch):
    monkeypatch.setattr(mpv_adapter.shutil, "which", lambda name: None)
    mpv_path = Path(r"C:\Program Files\mpv\mpv.exe")
    vlc_path = Path(r"C:\Program Files\VideoLAN\VLC\vlc.exe")
    if mpv_path.exists() or vlc_path.exists() or shutil.which("mpv") or shutil.which("vlc"):
        pytest.skip("a real player is installed — absence path not testable here")
    with pytest.raises(PlayerNotFound):
        mpv_adapter.find_player("")


# --- open_at: argv construction ---

def test_open_at_mpv_argv(tmp_path, monkeypatch, fake_mpv):
    video = make_video(tmp_path)
    captured = {}

    class FakePopen:
        def __init__(self, cmd, **kw):
            captured["cmd"] = cmd
            captured["kw"] = kw

    monkeypatch.setattr(mpv_adapter.subprocess, "Popen", FakePopen)
    mpv_adapter.open_at(video, 12.5, player_configured=fake_mpv)
    cmd = captured["cmd"]
    assert cmd[0] == fake_mpv
    assert "--start=12.500" in cmd
    assert "--idle=yes" in cmd  # single instance: stay open after end
    assert str(video) == cmd[-1]
    assert captured["kw"].get("shell") is False  # never shell=True (injection safety)


def test_open_at_negative_seconds_clamped(tmp_path, monkeypatch, fake_mpv):
    video = make_video(tmp_path)
    captured = {}

    class FakePopen:
        def __init__(self, cmd, **kw):
            captured["cmd"] = cmd

    monkeypatch.setattr(mpv_adapter.subprocess, "Popen", FakePopen)
    mpv_adapter.open_at(video, -5, player_configured=fake_mpv)
    assert "--start=0.000" in captured["cmd"]


def test_open_at_missing_file_raises(tmp_path, fake_mpv):
    with pytest.raises(PlayerLaunchFailed):
        mpv_adapter.open_at(tmp_path / "nope.mp4", 0, player_configured=fake_mpv)


def test_open_at_real_subprocess_launch(fake_mpv, tmp_path):
    """Real Popen with a fake player exe — proves the launch path works on this machine."""
    video = make_video(tmp_path)
    proc = mpv_adapter.open_at(video, 3.0, player_configured=fake_mpv)
    assert isinstance(proc, subprocess.Popen)
    proc.wait(timeout=10)  # cmd.exe errors out on the args — that's fine; launch is what we test
    assert proc.returncode is not None
