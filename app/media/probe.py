"""ffprobe metadata extraction + validation."""
from __future__ import annotations

import contextlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..core.errors import NoAudioStream, ProbeFailed, VideoInvalid


@dataclass
class ProbeResult:
    duration_seconds: float
    has_audio: bool
    audio_codec: str
    video_codec: str
    width: int
    height: int
    raw: dict


def probe_video(ffprobe: str, path: str | Path) -> ProbeResult:
    p = Path(path)
    if not p.exists():
        raise VideoInvalid(f"ไม่พบไฟล์: {p}")
    if not p.is_file():
        raise VideoInvalid(f"ไม่ใช่ไฟล์: {p}")
    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(p),
    ]
    try:
        # encoding="utf-8": ffmpeg writes UTF-8 to stderr even on Thai Windows (cp874 locale);
        # errors="replace": tolerate invalid bytes instead of crashing the reader thread.
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, shell=False,
                             encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        raise ProbeFailed("ffprobe timeout") from e
    if out.returncode != 0:
        raise ProbeFailed(out.stderr.strip()[:500] or "ffprobe returncode != 0")
    try:
        data = json.loads(out.stdout)
    except json.JSONDecodeError as e:
        raise ProbeFailed("ffprobe output ไม่ใช่ JSON") from e

    streams = data.get("streams", [])
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    video = next((s for s in streams if s.get("codec_type") == "video"), None)

    duration = 0.0
    fmt = data.get("format", {})
    if "duration" in fmt:
        try:
            duration = float(fmt["duration"])
        except (TypeError, ValueError):
            duration = 0.0
    if duration <= 0 and audio and "duration" in audio:
        with contextlib.suppress(TypeError, ValueError):
            duration = float(audio["duration"])

    if not audio:
        raise NoAudioStream(f"ไม่มี audio stream ใน {p.name}")
    if duration <= 0:
        raise VideoInvalid(f"duration ไม่ถูกต้อง ({duration})")
    # ฟีเจอร์ #49: ไฟล์เสียงล้วน (.wav/.mp3/...) ไม่มี video stream — ยอมรับ
    # (เดิมปฏิเสธ "ไม่มี video stream" ทำให้ import .wav จากหน้า Record ไม่ได้)

    return ProbeResult(
        duration_seconds=duration,
        has_audio=True,
        audio_codec=audio.get("codec_name", ""),
        video_codec=video.get("codec_name", "") if video else "",
        width=int(video.get("width", 0) or 0) if video else 0,
        height=int(video.get("height", 0) or 0) if video else 0,
        raw=data,
    )
