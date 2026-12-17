"""ฟีเจอร์ #49: Queue/Import รับไฟล์เสียงนอกเหนือ .mp4 (.wav/.mp3/...).

กติกาที่ล็อกในเทสต์:
- media/formats.py: allowlist suffix + scan_media_files (recursive / ไม่ recursive)
- media/probe.py: ไฟล์ audio-only (ไม่มี video stream) ผ่านได้ —
  video_codec="" / width=height=0; error no-audio + duration ไม่ถูกต้องยังคงอยู่
- ImportPage: ลาก .wav/.mp3 เข้า pending ได้ตรง ๆ (.txt ยังถูกกรอง)
- e2e pipeline บน .wav อยู่ใน tests/integration/test_pipeline_e2e.py
"""
from __future__ import annotations

import subprocess

import pytest

from app.core.errors import ProbeFailed, VideoInvalid
from app.media.formats import (
    SUPPORT_FILTER,
    SUPPORTED_SUFFIXES,
    is_supported_media,
    scan_media_files,
)
from app.media.probe import probe_video


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def _gen_media(ffmpeg: str, src, *, codec_args: list[str]) -> None:
    """สร้างไฟล์ทดสอบจริงด้วย ffmpeg (tone 2 วิ) — ไม่ต้อง commit binary."""
    res = subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-f", "lavfi",
         "-i", "sine=frequency=440:duration=2", *codec_args, str(src)],
        capture_output=True, text=True, timeout=120, shell=False,
        encoding="utf-8", errors="replace",
    )
    assert res.returncode == 0, res.stderr


# --- formats.py: allowlist + scan ---
def test_supported_suffixes_all_in_filter():
    for s in SUPPORTED_SUFFIXES:
        assert s.lstrip(".") in SUPPORT_FILTER


@pytest.mark.parametrize("name", [
    "a.mp4", "b.wav", "c.mp3", "d.m4a", "e.aac", "f.flac", "g.ogg", "h.opus", "i.wma",
    "J.WAV", "K.MP3",  # case-insensitive
])
def test_is_supported_media_true(name, tmp_path):
    assert is_supported_media(tmp_path / name)


@pytest.mark.parametrize("name", ["x.txt", "y.exe", "z.mp4x", "noext", "archive.zip"])
def test_is_supported_media_false(name, tmp_path):
    assert not is_supported_media(tmp_path / name)


def test_scan_media_files_recursive_and_flat(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "b.wav").write_bytes(b"x")
    (tmp_path / "c.mp3").write_bytes(b"x")
    (tmp_path / "skip.txt").write_bytes(b"x")
    sub = tmp_path / "videos"
    sub.mkdir()
    (sub / "d.mp4").write_bytes(b"x")
    (sub / "e.wav").write_bytes(b"x")
    (sub / "skip.txt").write_bytes(b"x")

    rec = scan_media_files(tmp_path, recursive=True)
    assert sorted(p.name for p in rec) == ["a.mp4", "b.wav", "c.mp3", "d.mp4", "e.wav"]
    flat = scan_media_files(tmp_path, recursive=False)
    assert sorted(p.name for p in flat) == ["a.mp4", "b.wav", "c.mp3"]


# --- probe.py: ไฟล์เสียงล้วนผ่าน (ตัวบล็อกจริงของ #49) ---
def test_probe_audio_only_wav_ok(tmp_path, ffmpeg_paths):
    _, fp = ffmpeg_paths
    src = tmp_path / "lecture.wav"
    _gen_media(ffmpeg_paths[0], src, codec_args=["-ac", "1", "-ar", "16000"])
    r = probe_video(fp, src)
    assert r.has_audio
    assert 1.5 <= r.duration_seconds <= 2.5
    assert r.audio_codec == "pcm_s16le"
    assert r.video_codec == ""      # ไม่มี video stream — ไม่ใช่ error แล้ว (#49)
    assert r.width == 0 and r.height == 0


def test_probe_audio_only_mp3_ok(tmp_path, ffmpeg_paths):
    _, fp = ffmpeg_paths
    src = tmp_path / "song.mp3"
    _gen_media(ffmpeg_paths[0], src, codec_args=["-c:a", "libmp3lame", "-q:a", "4"])
    r = probe_video(fp, src)
    assert r.has_audio
    assert r.audio_codec == "mp3"
    assert r.video_codec == ""


def test_probe_fake_audio_file_still_fails(tmp_path, ffmpeg_paths):
    _, fp = ffmpeg_paths
    bad = tmp_path / "fake.wav"
    bad.write_bytes(b"this is not audio" * 100)
    with pytest.raises((ProbeFailed, VideoInvalid)):
        probe_video(fp, bad)


# --- ImportPage: drag-and-drop รับไฟล์เสียง ---
def _drop(page, paths):
    from PySide6 import QtCore, QtGui

    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(str(p)) for p in paths])
    ev = QtGui.QDropEvent(QtCore.QPoint(10, 10), QtCore.Qt.DropAction.CopyAction, mime,
                          QtCore.Qt.MouseButton.LeftButton,
                          QtCore.Qt.KeyboardModifier.NoModifier)
    page.dropEvent(ev)


def test_drop_wav_mp3_into_import_page(qapp, cfg, tmp_path):
    from app.ui.import_dialog import ImportPage

    (tmp_path / "rec.wav").write_bytes(b"x")
    (tmp_path / "song.mp3").write_bytes(b"x")
    (tmp_path / "skip.txt").write_bytes(b"x")
    page = ImportPage(cfg)
    try:
        _drop(page, [tmp_path / "rec.wav", tmp_path / "song.mp3", tmp_path / "skip.txt"])
        names = sorted(p.name for p in page.pending)
        assert names == ["rec.wav", "song.mp3"]  # .txt ยังถูกกรองเหมือนเดิม
    finally:
        page.close()
