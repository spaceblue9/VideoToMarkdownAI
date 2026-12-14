"""T405: relative frame assets + optional base64 embed + render with evidence."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.errors import ExportFailed
from app.export.assets import export_frame_assets
from app.export.markdown import render
from app.summarization.vision_merge import ChapterEvidence


def make_jpg(tmp_path: Path, name: str = "f.jpg", payload: bytes = b"fake-jpeg") -> Path:
    p = tmp_path / name
    p.write_bytes(payload)
    return p


def ev(src: Path | None, t: float = 10.0, review: bool = False) -> ChapterEvidence:
    return ChapterEvidence(
        t_seconds=t, time_display="00:00:10", description="คำอธิบายเฟรม",
        source_path=str(src) if src else "", needs_review=review,
    )


# --- file mode -------------------------------------------------------------------

def test_file_mode_copies_frames_relative(tmp_path):
    src = make_jpg(tmp_path, "frame.jpg", b"JPEGDATA")
    out_md = tmp_path / "out" / "video.md"
    out_md.parent.mkdir(parents=True)
    e = ev(src)
    export_frame_assets([e], out_md, embed_base64=False)
    assert e.image_ref.startswith("video_frames/")
    assert e.image_ref.endswith(".jpg")
    copied = out_md.parent / e.image_ref
    assert copied.exists()
    assert copied.read_bytes() == b"JPEGDATA"
    assert "/" in e.image_ref and "\\" not in e.image_ref  # relative, forward slashes


def test_file_mode_never_touches_source(tmp_path):
    src = make_jpg(tmp_path, "frame.jpg", b"SOURCE")
    out_md = tmp_path / "video.md"
    e = ev(src)
    export_frame_assets([e], out_md)
    assert src.read_bytes() == b"SOURCE"  # source frame unchanged


def test_missing_source_frame_keeps_empty_ref(tmp_path):
    out_md = tmp_path / "video.md"
    e = ev(None)
    export_frame_assets([e], out_md)
    assert e.image_ref == ""


def test_file_mode_atomic_replace_own_previous(tmp_path):
    src = make_jpg(tmp_path, "frame.jpg", b"V2")
    out_md = tmp_path / "video.md"
    e = ev(src)
    export_frame_assets([e], out_md)
    export_frame_assets([e], out_md)  # rerun (regeneration) -> replaced, no .tmp left
    assert (out_md.parent / e.image_ref).read_bytes() == b"V2"
    assert not list(out_md.parent.rglob("*.tmp"))


# --- embed mode --------------------------------------------------------------------

def test_embed_mode_data_uri(tmp_path):
    src = make_jpg(tmp_path, "frame.jpg", b"EMBEDME")
    out_md = tmp_path / "video.md"
    e = ev(src)
    export_frame_assets([e], out_md, embed_base64=True)
    import base64

    assert e.image_ref.startswith("data:image/jpeg;base64,")
    b64 = e.image_ref.split(",", 1)[1]
    assert base64.b64decode(b64) == b"EMBEDME"
    assert not (out_md.parent / "video_frames").exists()  # no folder in embed mode


def test_embed_mode_size_bound(tmp_path, monkeypatch):
    import app.export.assets as assets

    monkeypatch.setattr(assets, "_MAX_EMBED_TOTAL_BYTES", 10)
    src = make_jpg(tmp_path, "big.jpg", b"x" * 100)
    e = ev(src)
    with pytest.raises(ExportFailed):
        export_frame_assets([e], tmp_path / "video.md", embed_base64=True)


# --- render integration --------------------------------------------------------------

def _transcript_and_doc():
    from app.core.models import Chapter, ChaptersDoc, Segment, Transcript

    t = Transcript(video_id="vid_x", duration_seconds=30.0, language="th",
                   segments=[Segment(id=0, start=0.0, end=15.0, text="a"),
                             Segment(id=1, start=15.0, end=30.0, text="b")])
    d = ChaptersDoc(chapters=[Chapter(title="บท", start_segment_id=0, end_segment_id=1,
                                      summary="สรุป")],
                    overview="overview", takeaways=["t"], glossary=[], limitations=[])
    return t, d


def test_render_includes_chapter_evidence_image(tmp_path):
    t, d = _transcript_and_doc()
    e = ev(make_jpg(tmp_path, "f.jpg"), t=5.0)
    e.time_display = "00:00:05"
    e.image_ref = "video_frames/frame_0000.jpg"
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m",
                 evidence_by_chapter={0: [e]}, unmatched_frames=[])
    assert "![เฟรมเวลา 00:00:05](video_frames/frame_0000.jpg)" in out
    assert "คำอธิบายเฟรม" in out


def test_render_missing_ref_falls_back_to_text(tmp_path):
    t, d = _transcript_and_doc()
    e = ev(None)
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m",
                 evidence_by_chapter={0: [e]})
    assert "ภาพแนบไม่พร้อม" in out
    assert "00:00:10" in out


def test_render_review_marker_on_code_frame(tmp_path):
    from app.core.models import UNCERTAIN_MARKER

    t, d = _transcript_and_doc()
    e = ev(make_jpg(tmp_path, "f.jpg"), review=True)
    e.contains_code = True
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m",
                 evidence_by_chapter={0: [e]})
    assert UNCERTAIN_MARKER in out


def test_render_unmatched_frames_section(tmp_path):
    t, d = _transcript_and_doc()
    e = ev(make_jpg(tmp_path, "f.jpg"), t=99.0)
    e.time_display = "00:01:39"
    e.image_ref = "video_frames/frame_0001.jpg"
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m", unmatched_frames=[e])
    assert "ภาพเฟรมที่ไม่ผูกกับบทใด" in out
    assert "00:01:39" in out


def test_render_without_evidence_has_no_image_section(tmp_path):
    t, d = _transcript_and_doc()
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m")
    assert "![เฟรมเวลา" not in out
    assert "ภาพเฟรมที่ไม่ผูกกับบทใด" not in out


def test_render_never_leaks_absolute_source_path(tmp_path):
    t, d = _transcript_and_doc()
    src = make_jpg(tmp_path, "f.jpg")
    e = ev(src)
    e.image_ref = "video_frames/frame_0000.jpg"
    out = render(t, d, video_id="vid_x", source_filename="v.mp4",
                 provider_id="mock", model_id="m", evidence_by_chapter={0: [e]})
    assert str(tmp_path) not in out
    assert str(src) not in out
