"""T401: representative slide-frame extraction with timestamps + perceptual dedup.

Design (local-only, no new dependencies):
- candidate times = ffmpeg scene-change detection (select=gt(scene,X),showinfo)
  merged with uniform interval samples (guarantees baseline coverage), clamped
  to [0, duration]
- near-duplicate removal via average-hash (aHash 64-bit) computed from a 32x32
  grayscale decode through ffmpeg rawvideo pipe + numpy (both already present)
- survivors exported as JPEG (q=4) into tmp_dir — source MP4 is never touched
- every FrameRef carries its true timestamp (from the actual seek) + sha256
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

_PTS_TIME_RE = re.compile(r"pts_time:\s*([0-9]+(?:\.[0-9]+)?)")


@dataclass(frozen=True)
class FrameRef:
    index: int
    t_seconds: float
    path: Path
    sha256: str


def _run(cmd: list[str], *, timeout: int = 600) -> subprocess.CompletedProcess:
    # encoding/errors: same reason as ffmpeg.py — Thai paths in stderr must not crash
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          shell=False, encoding="utf-8", errors="replace")


def scene_change_times(ffmpeg: str, video_path: str | Path, *,
                       threshold: float = 0.35, timeout: int = 900) -> list[float]:
    """Timestamps (s) where scene score crosses threshold. Empty list = none found."""
    vf = f"select=gt(scene\\,{threshold}),showinfo"
    cmd = [ffmpeg, "-v", "info", "-i", str(video_path),
           "-vf", vf, "-fps_mode", "passthrough", "-f", "null", "-"]
    try:
        res = _run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return []
    if res.returncode != 0:
        return []
    times = [float(m.group(1)) for m in _PTS_TIME_RE.finditer(res.stderr or "")]
    # showinfo also logs the input stream itself (n:0 of source) — keep all matches;
    # dedup/clamp happens in extract_frames.
    return sorted(set(round(t, 3) for t in times))


def uniform_sample_times(duration_s: float, interval_s: float) -> list[float]:
    """Baseline candidates every interval_s, centered inside each interval."""
    if duration_s <= 0 or interval_s <= 0:
        return []
    n = int(duration_s // interval_s) + 1  # ceil-like: last partial interval counts
    return [round((i + 0.5) * interval_s, 3) for i in range(n)
            if (i + 0.5) * interval_s < duration_s]


@dataclass(frozen=True)
class FrameHash:
    """aHash bits + mean luma. Mean matters: solid-color frames all aHash to 0
    (relative comparison on uniform pixels), so luma separates red/blue/etc."""

    bits: int
    mean_luma: float


def frame_ahash(ffmpeg: str, video_path: str | Path, t: float) -> FrameHash:
    """Perceptual hash of the frame at time t (accurate seek, 32x32 gray)."""
    import numpy as np

    cmd = [ffmpeg, "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video_path),
           "-frames:v", "1", "-vf", "scale=32:32", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    # raw bytes on stdout: binary mode (text mode would corrupt bytes)
    res = subprocess.run(cmd, capture_output=True, timeout=120, shell=False)
    px = np.frombuffer(res.stdout, dtype=np.uint8)
    if px.size < 32 * 32:
        raise RuntimeError(f"frame decode failed at t={t}: {res.stderr[-200:]}")
    grid = px[: 32 * 32].reshape(32, 32)
    return _hash_from_grid(grid)


def _hash_from_grid(grid) -> FrameHash:
    mean = float(grid.mean())
    bits = 0
    for i, bit in enumerate((grid > mean).flatten()):
        if bit:
            bits |= 1 << i
    return FrameHash(bits=bits, mean_luma=mean)


def hamming64(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def dedup_by_ahash(items: list[tuple[float, FrameHash]], *, max_hamming: int = 6,
                   luma_tol: float = 20.0) -> list[float]:
    """Keep first of each near-duplicate group (global, time-independent).

    Two frames are duplicates when their aHash hamming distance <= max_hamming
    AND mean-luma difference <= luma_tol (guards the solid-color blind spot).
    items: (t_seconds, FrameHash) in any order. Returns kept timestamps sorted.
    """
    kept: list[tuple[float, FrameHash]] = []
    out: list[float] = []
    for t, fh in sorted(items):
        dup = any(
            hamming64(fh.bits, kh.bits) <= max_hamming
            and abs(fh.mean_luma - kh.mean_luma) <= luma_tol
            for _, kh in kept
        )
        if not dup:
            kept.append((t, fh))
            out.append(t)
    return out


def export_jpeg(ffmpeg: str, video_path: str | Path, t: float, out_path: str | Path,
                *, max_width: int = 1280, timeout: int = 120) -> Path:
    """Single accurate-seek JPEG export. Never modifies the source."""
    dst = Path(out_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    vf = f"scale='min({max_width},iw)':-2"
    cmd = [ffmpeg, "-y", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video_path),
           "-frames:v", "1", "-vf", vf, "-q:v", "4", str(dst)]
    res = _run(cmd, timeout=timeout)
    if res.returncode != 0 or not dst.exists():
        raise RuntimeError(f"jpeg export failed at t={t}: {res.stderr.strip()[:300]}")
    return dst


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_representative_frames(
    ffmpeg: str,
    video_path: str | Path,
    duration_s: float,
    out_dir: str | Path,
    *,
    sample_interval_s: float = 15.0,
    max_frames: int = 40,
    scene_threshold: float = 0.35,
    max_hamming: int = 6,
) -> list[FrameRef]:
    """Full T401 pipeline: candidates -> aHash dedup -> JPEG export.

    Returns FrameRef list ordered by time. out_dir receives frame_0000.jpg ...
    """
    video_path = Path(video_path)
    out_dir = Path(out_dir)
    if not video_path.exists():
        raise FileNotFoundError(str(video_path))

    scene = scene_change_times(ffmpeg, video_path, threshold=scene_threshold)
    uniform = uniform_sample_times(duration_s, sample_interval_s)
    candidates = sorted({t for t in scene + uniform if 0.0 <= t <= max(0.0, duration_s)})
    if not candidates:
        return []

    hashed: list[tuple[float, FrameHash]] = []
    for t in candidates:
        try:
            hashed.append((t, frame_ahash(ffmpeg, video_path, t)))
        except (RuntimeError, subprocess.TimeoutExpired):
            continue  # unreadable spot — skip, keep going
    kept = dedup_by_ahash(hashed, max_hamming=max_hamming)

    # cap: thin uniformly if still too many
    if len(kept) > max_frames:
        step = len(kept) / max_frames
        kept = [kept[min(len(kept) - 1, int(i * step))] for i in range(max_frames)]

    refs: list[FrameRef] = []
    for i, t in enumerate(kept):
        jpg = out_dir / f"frame_{i:04d}.jpg"
        export_jpeg(ffmpeg, video_path, t, jpg)
        refs.append(FrameRef(index=i, t_seconds=t, path=jpg, sha256=_sha256_file(jpg)))
    return refs
