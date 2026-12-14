"""T403/T404: merge visual evidence with chapters — grounding + review warnings."""
from __future__ import annotations

from app.core.models import UNCERTAIN_MARKER, Chapter, Segment, Transcript
from app.summarization.vision import VisionNote
from app.summarization.vision_merge import merge_visual_evidence


def make_transcript() -> Transcript:
    segs = [
        Segment(id=0, start=0.0, end=10.0, text="a"),
        Segment(id=1, start=10.0, end=20.0, text="b"),
        Segment(id=2, start=20.0, end=30.0, text="c"),
        Segment(id=3, start=30.0, end=40.0, text="d"),
        Segment(id=4, start=40.0, end=50.0, text="e"),
    ]
    return Transcript(video_id="vid_test", duration_seconds=50.0, language="th", segments=segs)


def make_chapters() -> list[Chapter]:
    return [
        Chapter(title="บทแรก", start_segment_id=0, end_segment_id=1, summary="s1"),
        Chapter(title="บทสอง", start_segment_id=2, end_segment_id=3, summary="s2"),
        Chapter(title="บทสาม", start_segment_id=4, end_segment_id=4, summary="s3"),
    ]


def note(t: float, desc: str = "คำอธิบาย", code: bool = False, spans: list[str] | None = None) -> VisionNote:
    return VisionNote(t_seconds=t, image_path="x.jpg", description=desc,
                      contains_code=code, uncertain_spans=spans or [])


# --- T403 grounding -------------------------------------------------------------------

def test_no_notes_empty_result():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [])
    assert r.evidence_by_chapter == {}
    assert r.unmatched == []
    assert r.review_warnings == []


def test_note_inside_chapter_range_binds_to_that_chapter():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(15.0)])
    assert 0 in r.evidence_by_chapter
    assert r.evidence_by_chapter[0][0].t_seconds == 15.0
    assert r.unmatched == []


def test_note_at_chapter_boundary_is_inclusive():
    # chapter 0 spans [0.0, 20.0]; t=20.0 is the end boundary of segment 1
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(20.0)])
    assert 0 in r.evidence_by_chapter
    assert r.unmatched == []


def test_note_in_gap_goes_unmatched_never_forced():
    # gap between chapter 0 end (20.0) and chapter 1 start (20.0)? no —
    # chapters cover 0-20, 20-40, 40-50 contiguously here; use out-of-range t
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(100.0)])
    assert r.evidence_by_chapter == {}
    assert len(r.unmatched) == 1
    assert r.unmatched[0].t_seconds == 100.0


def test_multiple_notes_same_chapter_sorted_by_time():
    notes = [note(35.0), note(25.0), note(30.0)]
    r = merge_visual_evidence(make_transcript(), make_chapters(), notes)
    ts = [e.t_seconds for e in r.evidence_by_chapter[1]]
    assert ts == [25.0, 30.0, 35.0]


def test_description_falls_back_to_uncertain_marker_when_empty():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(5.0, desc="   ")])
    assert r.evidence_by_chapter[0][0].description == UNCERTAIN_MARKER


def test_time_display_is_real_timestamp():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(65.0)])
    assert r.unmatched[0].time_display == "00:01:05"


# --- T404 code screenshots + review warnings --------------------------------------------

def test_code_frame_needs_review_and_warns_with_timestamp():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(15.0, code=True)])
    ev = r.evidence_by_chapter[0][0]
    assert ev.needs_review is True
    assert len(r.review_warnings) == 1
    assert "00:00:15" in r.review_warnings[0]          # source timestamp present
    assert UNCERTAIN_MARKER in r.review_warnings[0]


def test_uncertain_spans_need_review():
    r = merge_visual_evidence(
        make_transcript(), make_chapters(),
        [note(25.0, spans=["ตัวเลขท้ายสไลด์"])])
    ev = r.evidence_by_chapter[1][0]
    assert ev.needs_review is True
    assert any("00:00:25" in w for w in r.review_warnings)


def test_clean_frame_no_review_no_warning():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(15.0)])
    assert r.evidence_by_chapter[0][0].needs_review is False
    assert r.review_warnings == []


def test_unmatched_code_frame_also_warns():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(99.0, code=True)])
    assert r.unmatched[0].needs_review is True
    assert len(r.review_warnings) == 1


def test_ctx_serialization_includes_marker_for_review():
    r = merge_visual_evidence(make_transcript(), make_chapters(), [note(15.0, code=True)])
    ctx = r.evidence_by_chapter[0][0].to_ctx()
    assert ctx["needs_review"] is True
    assert ctx["marker"] == UNCERTAIN_MARKER
    assert ctx["ref"] == ""  # image_ref filled at export step (T405)
