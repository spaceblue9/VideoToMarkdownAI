"""Validator tests — reject invented segment ids / out-of-order / coverage (T112)."""
from __future__ import annotations

import pytest

from app.core.models import Segment, Transcript
from app.summarization.validators import validate_chapters, validate_overview


def transcript_with(n=10):
    segs = [Segment(id=i, start=i * 10.0, end=i * 10.0 + 9.0, text=f"ท{i}") for i in range(n)]
    t = Transcript(video_id="vid_x", duration_seconds=n * 10.0, language="th", segments=segs)
    return t


def test_valid_chapters():
    t = transcript_with(10)
    doc = {"chapters": [{"title": "บท 1", "start_segment_id": 0, "end_segment_id": 4,
                         "summary": "ส", "key_points": ["ก"], "examples": [], "uncertainty": []},
                        {"title": "บท 2", "start_segment_id": 5, "end_segment_id": 9,
                         "summary": "ส2", "key_points": [], "examples": [], "uncertainty": []}]}
    r = validate_chapters(doc, t)
    assert len(r.chapters) == 2
    assert r.chapters[0].start_segment_id == 0


def test_reject_invented_segment_id():
    t = transcript_with(5)
    doc = {"chapters": [{"title": "มโน", "start_segment_id": 99, "end_segment_id": 100,
                         "summary": "x", "key_points": []}]}
    with pytest.raises(ValueError):
        validate_chapters(doc, t)
    # or produces zero valid chapters with dropped info
    r = validate_chapters({"chapters": [
        {"title": "จริง", "start_segment_id": 0, "end_segment_id": 2, "summary": "s", "key_points": []},
        doc["chapters"][0],
    ]}, t)
    assert len(r.chapters) == 1
    assert any(d.get("reason") == "unknown_segment_ids" for d in r.dropped)


def test_reject_out_of_order():
    t = transcript_with(10)
    doc = {"chapters": [
        {"title": "B", "start_segment_id": 5, "end_segment_id": 9, "summary": "s", "key_points": []},
        {"title": "A", "start_segment_id": 0, "end_segment_id": 4, "summary": "s", "key_points": []},
    ]}
    # both individually valid order-wise; second start <= prev_end triggers warning+drop
    r = validate_chapters(doc, t)
    assert len(r.chapters) == 1  # A dropped as out-of-order after B
    assert r.chapters[0].title == "B"


def test_start_end_swap():
    t = transcript_with(6)
    doc = {"chapters": [{"title": "swap", "start_segment_id": 4, "end_segment_id": 1,
                         "summary": "s", "key_points": []}]}
    r = validate_chapters(doc, t)
    assert r.chapters[0].start_segment_id == 1
    assert r.chapters[0].end_segment_id == 4


def test_empty_chapters_list_raises():
    t = transcript_with(3)
    with pytest.raises(ValueError):
        validate_chapters({"chapters": []}, t)
    with pytest.raises(ValueError):
        validate_chapters({}, t)


def test_missing_title_gets_placeholder_and_warning():
    t = transcript_with(3)
    doc = {"chapters": [{"title": "", "start_segment_id": 0, "end_segment_id": 2,
                         "summary": "s", "key_points": []}]}
    r = validate_chapters(doc, t)
    assert r.chapters[0].title  # non-empty
    assert r.warnings


def test_coverage_warning():
    t = transcript_with(10)
    doc = {"chapters": [{"title": "only first", "start_segment_id": 0, "end_segment_id": 2,
                         "summary": "s", "key_points": []}]}
    r = validate_chapters(doc, t)
    assert any("coverage" in w for w in r.warnings)


def test_validate_overview_sanitizes():
    doc = {"overview": "  ภาพรวม ", "takeaways": [" a ", ""],
           "glossary": [{"term": "t", "definition": "d"}, {"bad": 1}, {"term": "x"}],
           "limitations": [" lim "]}
    out = validate_overview(doc)
    assert out["overview"] == "ภาพรวม"
    assert out["takeaways"] == ["a"]
    assert out["glossary"] == [{"term": "t", "definition": "d"}]
    assert out["limitations"] == ["lim"]


def test_validate_overview_empty_gets_marker():
    out = validate_overview({"overview": "  "})
    assert "ต้องตรวจสอบ" in out["overview"]
