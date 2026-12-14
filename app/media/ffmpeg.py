"""FFmpeg audio extraction + disk checks + temp cleanup."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from ..core.errors import DiskFull


def ensure_disk_space(path: str | Path, required_bytes: int) -> None:
    target = Path(path)
    # walk up to nearest existing ancestor
    probe = target
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    try:
        free = shutil.disk_usage(str(probe)).free
    except OSError as e:
        raise DiskFull(f"ตรวจดิสก์ไม่สำเร็จ: {e}") from e
    if free < required_bytes:
        raise DiskFull(f"พื้นที่ว่าง {free/1e9:.2f} GB <ที่ต้องการ {required_bytes/1e9:.2f} GB")


def extract_audio(
    ffmpeg: str,
    video_path: str | Path,
    out_wav: str | Path,
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    timeout: int = 1800,
    progress_callback=None,
) -> Path:
    """Extract mono PCM 16-bit WAV. Returns output path. Never touches the source MP4."""
    src = Path(video_path)
    dst = Path(out_wav)
    if not src.exists():
        raise FileNotFoundError(str(src))
    dst.parent.mkdir(parents=True, exist_ok=True)

    # require ~2x source size free (WAV 16kHz mono ~1.9MB/min, plus margin)
    src_size = src.stat().st_size
    ensure_disk_space(dst.parent, max(src_size * 2, 50 * 1024 * 1024))

    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-i", str(src),
        "-vn",                      # no video
        "-ac", str(channels),       # mono
        "-ar", str(sample_rate),    # 16 kHz
        "-acodec", "pcm_s16le",     # 16-bit PCM
        str(dst),
    ]
    try:
        # encoding="utf-8" + errors="replace": same reason as probe.py — ffmpeg stderr is UTF-8;
        # cp874 locale would crash on Thai filenames in the output.
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False,
                             encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        _safe_unlink(dst)
        raise RuntimeError("ffmpeg extraction timeout") from e
    if res.returncode != 0 or not dst.exists():
        _safe_unlink(dst)
        raise RuntimeError(f"ffmpeg failed: {res.stderr.strip()[:500]}")
    if progress_callback:
        progress_callback(1.0)
    return dst


def wav_duration_seconds(wav_path: str | Path) -> float:
    """Approx duration from WAV header (data chunk size / byte rate)."""
    import wave

    try:
        with wave.open(str(wav_path), "rb") as w:
            frames = w.getnframes()
            rate = w.getframerate()
            return frames / float(rate) if rate else 0.0
    except wave.Error:
        return 0.0


def _safe_unlink(p: Path) -> None:
    try:
        if p.exists():
            p.unlink()
    except OSError:
        pass


def temp_wav_dir() -> Path:
    d = Path(tempfile.mkdtemp(prefix="videomd_audio_"))
    return d
