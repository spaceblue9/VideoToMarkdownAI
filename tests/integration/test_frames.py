"""T401: frame extraction + perceptual dedup — real ffmpeg, synthetic scene videos."""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

from app.media.frames import (
    FrameHash,
    dedup_by_ahash,
    extract_representative_frames,
    frame_ahash,
    hamming64,
    scene_change_times,
    uniform_sample_times,
)


def make_scene_video(ffmpeg: str, dst: Path, colors: list[str], seg_s: float = 2.0) -> Path:
    """concat of solid-color segments -> deterministic scene changes."""
    inputs: list[str] = []
    for c in colors:
        inputs += ["-f", "lavfi", "-i", f"color=c={c}:s=160x120:r=10:d={seg_s}"]
    n = len(colors)
    fc = "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0"
    cmd = [ffmpeg, "-y", "-v", "error", *inputs,
           "-filter_complex", fc, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dst)]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                         encoding="utf-8", errors="replace")
    assert res.returncode == 0, res.stderr
    return dst


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --- pure logic ----------------------------------------------------------------

def test_uniform_sample_times():
    ts = uniform_sample_times(100.0, 15.0)
    assert ts == [7.5, 22.5, 37.5, 52.5, 67.5, 82.5, 97.5]
    assert uniform_sample_times(0.0, 15.0) == []
    assert uniform_sample_times(5.0, 0.0) == []


def test_dedup_same_content_within_gap():
    h = FrameHash(bits=0b1010, mean_luma=100.0)
    kept = dedup_by_ahash([(0.5, h), (1.0, h), (1.5, h)], max_hamming=6)
    assert kept == [0.5]


def test_dedup_near_identical_is_duplicate():
    h1 = FrameHash(bits=0b0000, mean_luma=50.0)
    h2 = FrameHash(bits=0b0001, mean_luma=50.0)  # hamming 1 <= 6, same luma
    kept = dedup_by_ahash([(0.0, h1), (2.0, h2)], max_hamming=6)
    assert kept == [0.0]


def test_dedup_different_content_survives():
    h1 = FrameHash(bits=0b0000000000, mean_luma=50.0)
    h2 = FrameHash(bits=0b1111111111, mean_luma=50.0)  # hamming 10 > 6
    kept = dedup_by_ahash([(0.0, h1), (5.0, h2)], max_hamming=6)
    assert kept == [0.0, 5.0]


def test_dedup_solid_colors_differ_by_luma():
    """Solid-color blind spot: both aHash to 0 bits, but luma separates them."""
    red = FrameHash(bits=0, mean_luma=76.0)
    blue = FrameHash(bits=0, mean_luma=29.0)
    kept = dedup_by_ahash([(0.0, red), (3.0, blue)], max_hamming=6, luma_tol=20.0)
    assert kept == [0.0, 3.0]


def test_dedup_static_slide_shown_twice():
    """Identical hash + luma far apart in time = same slide again -> duplicate."""
    h = FrameHash(bits=0b110011, mean_luma=80.0)
    kept = dedup_by_ahash([(1.0, h), (60.0, h)], max_hamming=6)
    assert kept == [1.0]


def test_hamming64():
    assert hamming64(0b1111, 0b0000) == 4
    assert hamming64(0b1010, 0b1010) == 0


# --- real ffmpeg ----------------------------------------------------------------

@pytest.fixture
def scene_video(ffmpeg_paths, tmp_path) -> Path:
    ff, _ = ffmpeg_paths
    return make_scene_video(ff, tmp_path / "scenes.mp4", ["red", "blue", "green"])


def test_scene_change_times_detects_boundaries(ffmpeg_paths, scene_video):
    ff, _ = ffmpeg_paths
    times = scene_change_times(ff, scene_video, threshold=0.35)
    # boundaries near 0 (first frame), 2.0, 4.0
    assert any(abs(t - 2.0) < 0.4 for t in times), times
    assert any(abs(t - 4.0) < 0.4 for t in times), times


def test_extract_frames_one_per_scene(ffmpeg_paths, scene_video, tmp_path):
    ff, _ = ffmpeg_paths
    refs = extract_representative_frames(
        ff, scene_video, duration_s=6.0, out_dir=tmp_path / "frames",
        sample_interval_s=1.0, scene_threshold=0.35)
    assert 2 <= len(refs) <= 5, [r.t_seconds for r in refs]
    for r in refs:
        assert r.path.exists() and r.path.stat().st_size > 0
        assert len(r.sha256) == 64
        assert 0.0 <= r.t_seconds <= 6.0
        assert sha256(r.path) == r.sha256
    assert [r.index for r in refs] == list(range(len(refs)))


def test_extract_frames_dedup_collapses_static_segment(ffmpeg_paths, tmp_path):
    """4s of red then 2s of blue with fine sampling -> ~2 frames, not ~12."""
    ff, _ = ffmpeg_paths
    v = make_scene_video(ff, tmp_path / "static.mp4", ["red", "red", "red", "red", "blue", "blue"],
                         seg_s=1.0)
    refs = extract_representative_frames(
        ff, v, duration_s=6.0, out_dir=tmp_path / "out", sample_interval_s=0.5)
    assert len(refs) <= 3, [r.t_seconds for r in refs]


def test_extract_frames_max_frames_cap(ffmpeg_paths, scene_video, tmp_path):
    ff, _ = ffmpeg_paths
    refs = extract_representative_frames(
        ff, scene_video, duration_s=6.0, out_dir=tmp_path / "f2",
        sample_interval_s=0.5, max_frames=2)
    assert len(refs) <= 2


def test_extract_frames_source_untouched(ffmpeg_paths, scene_video, tmp_path):
    ff, _ = ffmpeg_paths
    before = sha256(scene_video)
    extract_representative_frames(ff, scene_video, duration_s=6.0,
                                  out_dir=tmp_path / "f3", sample_interval_s=1.0)
    assert sha256(scene_video) == before


def test_frame_ahash_stable_and_discriminating(ffmpeg_paths, scene_video):
    ff, _ = ffmpeg_paths
    h_red_1 = frame_ahash(ff, scene_video, 0.5)
    h_red_2 = frame_ahash(ff, scene_video, 1.5)
    h_blue = frame_ahash(ff, scene_video, 3.0)
    assert h_red_1 == h_red_2                    # same color -> identical hash
    # solid colors: bits may tie, luma must separate (red 76 vs blue 29)
    assert abs(h_red_1.mean_luma - h_blue.mean_luma) > 20


def test_extract_frames_missing_video_raises(ffmpeg_paths, tmp_path):
    ff, _ = ffmpeg_paths
    with pytest.raises(FileNotFoundError):
        extract_representative_frames(ff, tmp_path / "nope.mp4", 10.0, tmp_path / "o")
