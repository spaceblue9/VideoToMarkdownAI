"""mpv adapter — seek by seconds using subprocess list args (shell=False).

mpv invocation (verified against installed mpv 0.42.0, 2026-12-11):
  mpv --force-window=yes --start=<seconds> "<file>"
NOTE: `--no-video-title-show` is NOT an mpv option (mpv shows no title OSD by
default) — removed after live launch failed with rc=1 on 0.42.0.
VLC optional adapter fallback.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..core.errors import PlayerLaunchFailed, PlayerNotFound


def find_player(configured: str = "") -> tuple[str, str]:
    """Return (kind, path) where kind in {mpv, vlc}."""
    if configured and Path(configured).exists():
        name = Path(configured).name.lower()
        if "mpv" in name:
            return "mpv", configured
        if "vlc" in name:
            return "vlc", configured
        raise PlayerNotFound(f"โปรแกรมที่ระบุไม่ใช่ mpv/vlc: {configured}")
    mpv = shutil.which("mpv")
    if mpv:
        return "mpv", mpv
    for cand in (
        Path(r"C:\Program Files\mpv\mpv.exe"),
        Path(r"C:\Program Files (x86)\mpv\mpv.exe"),
        # winget shinchiro.mpv installs to "MPV Player" (found live 2026-12-11)
        Path(r"C:\Program Files\MPV Player\mpv.exe"),
        Path(r"C:\Program Files (x86)\MPV Player\mpv.exe"),
    ):
        if cand.exists():
            return "mpv", str(cand)
    vlc = shutil.which("vlc") or (
        str(Path(r"C:\Program Files\VideoLAN\VLC\vlc.exe"))
        if Path(r"C:\Program Files\VideoLAN\VLC\vlc.exe").exists() else ""
    )
    if vlc:
        return "vlc", vlc
    raise PlayerNotFound("ไม่พบ mpv หรือvlc ในเครื่อง — ติดตั้ง mpv หรือระบุ player_path ใน Settings")


def open_at(path: str | Path, seconds: float, *, player_configured: str = "",
            single_instance: bool = True) -> subprocess.Popen:
    """Launch player seeking to `seconds`. Argument list only; shell=False always."""
    kind, exe = find_player(player_configured)
    p = Path(path)
    if not p.exists():
        raise PlayerLaunchFailed(f"ไม่พบไฟล์วิดีโอ: {p}")
    if kind == "mpv":
        cmd = [
            exe,
            "--force-window=yes",
            f"--start={max(0.0, float(seconds)):.3f}",
        ]
        if single_instance:
            # stay open after end; UI-level throttle prevents rapid duplicate spawns
            cmd.append("--idle=yes")
        cmd.append(str(p))
    else:  # vlc
        cmd = [exe, f"--start-time={max(0.0, float(seconds)):.3f}", "--one-instance", str(p)]
    try:
        return subprocess.Popen(cmd, shell=False, close_fds=True)
    except OSError as e:
        raise PlayerLaunchFailed(str(e)) from e
