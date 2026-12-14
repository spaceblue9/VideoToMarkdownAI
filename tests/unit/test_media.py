"""Media tests using REAL ffmpeg/ffprobe binaries on synthetic fixtures (T102, T104, AC-14)."""
from __future__ import annotations

import pytest

from app.core.errors import NoAudioStream, ProbeFailed, VideoInvalid
from app.media.ffmpeg import extract_audio, wav_duration_seconds
from app.media.probe import probe_video


def test_probe_valid_video(sample_video, ffmpeg_paths):
    _, fp = ffmpeg_paths
    r = probe_video(fp, sample_video)
    assert r.has_audio
    assert 5.0 <= r.duration_seconds <= 7.0
    assert r.video_codec == "h264"


def test_probe_no_audio_raises(noaudio_video, ffmpeg_paths):
    _, fp = ffmpeg_paths
    with pytest.raises(NoAudioStream):
        probe_video(fp, noaudio_video)


def test_probe_missing_file(ffmpeg_paths):
    _, fp = ffmpeg_paths
    with pytest.raises(VideoInvalid):
        probe_video(fp, "Z:/nonexistent/file.mp4")


def test_probe_corrupt_file(tmp_path, ffmpeg_paths):
    _, fp = ffmpeg_paths
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"not a video at all" * 100)
    with pytest.raises((ProbeFailed, VideoInvalid)):
        probe_video(fp, bad)


def test_extract_audio_produces_wav(sample_video, tmp_path, ffmpeg_paths):
    ff, _ = ffmpeg_paths
    out = tmp_path / "audio.wav"
    extract_audio(ff, sample_video, out)
    assert out.exists() and out.stat().st_size > 1000
    dur = wav_duration_seconds(out)
    assert 5.0 <= dur <= 7.0
    # source untouched
    assert sample_video.exists()


def test_extract_audio_no_audio_fails(noaudio_video, tmp_path, ffmpeg_paths):
    ff, _ = ffmpeg_paths
    out = tmp_path / "audio.wav"
    with pytest.raises(RuntimeError):
        extract_audio(ff, noaudio_video, out)
    assert not out.exists()  # temp cleaned


def test_extract_audio_missing_ffmpeg_raises(sample_video, tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_audio("/nonexistent/ffmpeg.exe", sample_video, tmp_path / "a.wav")


def test_probe_thai_filename(sample_video, tmp_path, ffmpeg_paths):
    """Regression bug #15: ffprobe/ffmpeg stderr is UTF-8; on Thai Windows (cp874 locale)
    subprocess text-mode decoding crashed on Thai filenames -> stdout None -> JSON fail.
    Fix: encoding='utf-8', errors='replace' on all media subprocess calls."""
    import shutil

    _, fp = ffmpeg_paths
    thai = tmp_path / "การเดินทาง_5_ระยะของโปรเจกต์.mp4"
    shutil.copy2(sample_video, thai)
    r = probe_video(fp, thai)
    assert r.has_audio
    assert 5.0 <= r.duration_seconds <= 7.0


def test_extract_audio_thai_filename(sample_video, tmp_path, ffmpeg_paths):
    """Regression bug #15 (extraction side): Thai-named source must extract fine."""
    import shutil

    ff, _ = ffmpeg_paths
    thai = tmp_path / "ทดสอบ_เสียงไทย.wav.mp4"
    shutil.copy2(sample_video, thai)
    out = tmp_path / "audio.wav"
    extract_audio(ff, thai, out)
    assert out.exists() and out.stat().st_size > 1000
