"""videomd:// open-url flow with real DB mapping + stubbed player launch.

No mpv/VLC required: open_at is captured, registry untouched.
"""
from __future__ import annotations

import pytest

from app.core.config import AppConfig
from app.player import mpv_adapter, open_url
from app.storage.video_repository import VideoRepository


@pytest.fixture
def player_calls(monkeypatch):
    calls: list[tuple] = []

    def fake_open_at(path, seconds, **kw):
        calls.append((str(path), seconds, kw))
        return object()  # not a real Popen; handle_open_url only checks for exceptions

    monkeypatch.setattr(mpv_adapter, "open_at", fake_open_at)
    monkeypatch.setattr(open_url, "_throttle_last", 0.0)
    return calls


@pytest.fixture
def registered_video(db, tmp_path, monkeypatch):
    video = tmp_path / "movie.mp4"
    video.write_bytes(b"fake-video-bytes")
    rec = VideoRepository(db).register(video)
    monkeypatch.setattr(open_url, "Database", lambda *a, **k: db)
    return rec, video


def test_open_url_resolves_and_launches(registered_video, player_calls):
    rec, video = registered_video
    cfg = AppConfig()
    rc = open_url.handle_open_url(f"videomd://open?id={rec.video_id}&t=42.7", cfg, gui=False)
    assert rc == 0
    assert player_calls == [(str(video.resolve()), 42.7, {"player_configured": ""})]


def test_open_url_unknown_id_returns_3(registered_video, player_calls):
    cfg = AppConfig()
    rc = open_url.handle_open_url("videomd://open?id=vid_doesnotexist&t=0", cfg, gui=False)
    assert rc == 3
    assert player_calls == []


def test_open_url_missing_file_returns_3(registered_video, player_calls, tmp_path, monkeypatch):
    rec, video = registered_video
    video.unlink()  # simulate moved/deleted source -> relink required
    # avoid a real disk-walk for relink candidates in the test environment
    monkeypatch.setattr("app.player.video_resolver._search_candidates", lambda *a, **k: [])
    cfg = AppConfig()
    rc = open_url.handle_open_url(f"videomd://open?id={rec.video_id}&t=0", cfg, gui=False)
    assert rc == 3
    assert player_calls == []


def test_open_url_invalid_uri_returns_2(registered_video, player_calls):
    cfg = AppConfig()
    for bad in ("videomd://open?id=..&t=0", "https://evil.test/x", "videomd://open?id=a&t=abc"):
        assert open_url.handle_open_url(bad, cfg, gui=False) == 2
    assert player_calls == []


def test_open_url_throttles_rapid_repeats(registered_video, player_calls):
    rec, _ = registered_video
    cfg = AppConfig()
    uri = f"videomd://open?id={rec.video_id}&t=5"
    assert open_url.handle_open_url(uri, cfg, gui=False) == 0
    assert open_url.handle_open_url(uri, cfg, gui=False) == 0  # throttled
    assert len(player_calls) == 1  # player launched exactly once
