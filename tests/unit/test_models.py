"""Model tests — transcript validation, ids, timestamps."""
from __future__ import annotations

import pytest

from app.core.models import VIDEO_ID_RE, Segment, Transcript, new_video_id


def test_new_ids_match_allowlist():
    for vid in (new_video_id(),):
        assert VIDEO_ID_RE.match(vid)


def test_transcript_roundtrip():
    t = Transcript(video_id="vid_1", duration_seconds=100.0, language="th",
                   segments=[Segment(0, 1.0, 2.0, "สวัสดี"), Segment(1, 3.0, 4.0, "hello")])
    t.validate()
    d = t.to_dict()
    assert d["schema_version"] == 1
    t2 = Transcript.from_dict(d)
    assert t2.language == "th" and len(t2.segments) == 2


def test_from_dict_rejects_bad_schema():
    with pytest.raises(ValueError):
        Transcript.from_dict({"schema_version": 99, "video_id": "x", "duration_seconds": 1,
                              "segments": []})


def test_validate_rejects_non_ascending():
    t = Transcript(video_id="v", duration_seconds=100.0, language="th",
                   segments=[Segment(0, 50, 60, "a"), Segment(1, 10, 20, "b")])
    with pytest.raises(ValueError):
        t.validate()


def test_validate_rejects_beyond_duration():
    t = Transcript(video_id="v", duration_seconds=10.0, language="th",
                   segments=[Segment(0, 5, 99, "a")])
    with pytest.raises(ValueError):
        t.validate()


def test_validate_rejects_negative():
    t = Transcript(video_id="v", duration_seconds=10.0, language="th",
                   segments=[Segment(0, -5, 2, "a")])
    with pytest.raises(ValueError):
        t.validate()


def test_validate_rejects_id_gap():
    t = Transcript(video_id="v", duration_seconds=100.0, language="th",
                   segments=[Segment(0, 1, 2, "a"), Segment(2, 3, 4, "b")])
    with pytest.raises(ValueError):
        t.validate()


def test_validate_accepts_empty():
    Transcript(video_id="v", duration_seconds=0.0, language="", segments=[]).validate()
