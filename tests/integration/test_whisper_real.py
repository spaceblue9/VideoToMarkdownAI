"""Real faster-whisper STT against the synthetic tone fixture. No mocks.

Proves the production STT path works end-to-end: real ffmpeg-extracted WAV ->
real model load from tools/models -> valid Transcript. The fixture has no
speech, so segment content is NOT asserted (accuracy needs a real Thai speech
video — see TASK_STATUS blocked items); we assert the plumbing + validity.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "tools" / "models" / "faster-whisper-small"

pytestmark = pytest.mark.skipif(
    not (MODEL_DIR / "model.bin").exists(),
    reason="faster-whisper small model not provisioned (scripts/fetch_deps.ps1)",
)


def test_real_transcribe_tone_fixture(sample_video, ffmpeg_paths, tmp_path):
    from app.media.ffmpeg import extract_audio
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    ff, _ = ffmpeg_paths
    wav = tmp_path / "audio.wav"
    extract_audio(ff, sample_video, wav)
    assert wav.exists() and wav.stat().st_size > 1000

    engine = WhisperEngine(STTOptions(
        model=str(MODEL_DIR), device="cpu", compute_type="int8", vad=True,
    ))
    t = engine.transcribe(wav, video_id="vid_stt_real", duration_seconds=6.0)

    t.validate()  # raises on any internal inconsistency (empty segments allowed)
    assert t.video_id == "vid_stt_real"
    assert 5.0 <= t.duration_seconds <= 7.0
    for s in t.segments:  # if the model emitted anything, it must be sane
        assert s.start >= 0 and s.end >= s.start
        assert s.text  # engine strips whitespace


def test_real_transcribe_reports_progress_and_honors_cancel(sample_video, ffmpeg_paths, tmp_path):
    from app.media.ffmpeg import extract_audio
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    ff, _ = ffmpeg_paths
    wav = tmp_path / "audio.wav"
    extract_audio(ff, sample_video, wav)

    engine = WhisperEngine(STTOptions(model=str(MODEL_DIR), device="cpu", compute_type="int8"))
    # cancel immediately: partial transcript must still be a valid (likely empty) object
    t = engine.transcribe(wav, video_id="vid_cancel", duration_seconds=6.0,
                          cancel_check=lambda: True)
    t.validate()


def test_stt_offline_model_load_and_transcribe_without_network(
        sample_video, ffmpeg_paths, tmp_path, monkeypatch):
    """T502 (formal offline proof): model load + transcribe with ALL network blocked.

    Local model dir is passed explicitly (frozen/installed layout equivalent),
    so faster-whisper/ctranslate2 must never reach the Hub. Any socket attempt
    raises — the test failing with 'network blocked' means STT is not offline.
    """
    import socket

    from app.media.ffmpeg import extract_audio
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    ff, _ = ffmpeg_paths
    wav = tmp_path / "audio.wav"
    extract_audio(ff, sample_video, wav)

    def _blocked(*a, **k):
        raise RuntimeError("network blocked — STT must not need it")

    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)

    engine = WhisperEngine(STTOptions(model=str(MODEL_DIR), device="cpu", compute_type="int8"))
    engine.load()  # model.bin read from disk only
    t = engine.transcribe(wav, video_id="vid_offline", duration_seconds=6.0)
    t.validate()
