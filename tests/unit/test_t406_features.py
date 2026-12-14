"""T406: review questions, summary length presets, template customization."""
from __future__ import annotations

import pytest

from app.core.config import AppConfig
from app.core.errors import ExportFailed
from app.core.models import Chapter, ChaptersDoc, Segment, Transcript
from app.export.markdown import render
from app.providers.mock import MockProvider
from app.summarization.prompts import chapter_user_prompt, length_directive
from app.summarization.summarizer import Summarizer
from app.summarization.validators import validate_overview

# --- review questions -----------------------------------------------------------------

def test_validate_overview_extracts_review_questions():
    out = validate_overview({
        "overview": "x", "takeaways": [], "glossary": [], "limitations": [],
        "review_questions": ["คำถาม 1", "  ", "คำถาม 2"],
    })
    assert out["review_questions"] == ["คำถาม 1", "คำถาม 2"]


def test_validate_overview_review_questions_missing_is_empty():
    out = validate_overview({"overview": "x"})
    assert out["review_questions"] == []


def test_chapters_doc_roundtrip_review_questions():
    d = ChaptersDoc(review_questions=["q1", "q2"])
    d2 = ChaptersDoc.from_dict(d.to_dict())
    assert d2.review_questions == ["q1", "q2"]


def test_chapters_doc_legacy_dict_without_review_questions():
    """Schema v1 docs saved before T406 must load with empty list."""
    d = ChaptersDoc.from_dict({"schema_version": 1, "chapters": [], "overview": "o"})
    assert d.review_questions == []


def test_render_review_questions_section():
    t = Transcript(video_id="v", duration_seconds=10.0, language="th",
                   segments=[Segment(0, 0.0, 10.0, "a")])
    d = ChaptersDoc(chapters=[Chapter(title="บท", start_segment_id=0, end_segment_id=0,
                                      summary="s")],
                    review_questions=["ประเด็นหลักของบทนี้คืออะไร?"])
    out = render(t, d, video_id="v", source_filename="v.mp4",
                 provider_id="mock", model_id="m")
    assert "## คำถามทบทวน" in out
    assert "ประเด็นหลักของบทนี้คืออะไร?" in out


def test_render_without_review_questions_no_section():
    t = Transcript(video_id="v", duration_seconds=10.0, language="th",
                   segments=[Segment(0, 0.0, 10.0, "a")])
    d = ChaptersDoc(chapters=[Chapter(title="บท", start_segment_id=0, end_segment_id=0,
                                      summary="s")])
    out = render(t, d, video_id="v", source_filename="v.mp4",
                 provider_id="mock", model_id="m")
    assert "## คำถามทบทวน" not in out


async def test_summarizer_passes_review_questions_to_doc():
    # mock chapter spans segments 0..1 -> transcript needs both ids present
    t = Transcript(video_id="v", duration_seconds=5.0, language="th",
                   segments=[Segment(0, 0.0, 2.5, "สวัสดี"), Segment(1, 2.5, 5.0, "ทดสอบ")])
    result = await Summarizer(MockProvider()).run(t)
    assert result.doc.review_questions == ["คำถามทบทวนทดสอบ: ประเด็นสำคัญคืออะไร?"]


# --- length presets ---------------------------------------------------------------------

def test_length_directive_mapping_and_fallback():
    assert "1-2 ประโยค" in length_directive("short")
    assert "2-4 ประโยค" in length_directive("medium")
    assert "4-6 ประโยค" in length_directive("detailed")
    assert length_directive("garbage") == length_directive("medium")  # safe fallback


def test_chapter_prompt_contains_preset_directive():
    p_short = chapter_user_prompt("chunk", "short")
    p_detail = chapter_user_prompt("chunk", "detailed")
    assert length_directive("short") in p_short
    assert length_directive("detailed") in p_detail
    assert p_short != p_detail


async def test_summarizer_uses_preset_in_prompts():
    t = Transcript(video_id="v", duration_seconds=5.0, language="th",
                   segments=[Segment(0, 0.0, 2.5, "สวัสดี"), Segment(1, 2.5, 5.0, "ทดสอบ")])
    provider = MockProvider()
    await Summarizer(provider, length_preset="short").run(t)
    chapter_call = next(c for c in provider.calls if "CHAPTERS_JSON" in str(c["messages"]))
    assert length_directive("short") in str(chapter_call["messages"])


# --- template customization ----------------------------------------------------------------

def _doc_and_transcript():
    t = Transcript(video_id="v", duration_seconds=10.0, language="th",
                   segments=[Segment(0, 0.0, 10.0, "a")])
    d = ChaptersDoc(chapters=[Chapter(title="บท", start_segment_id=0, end_segment_id=0,
                                      summary="s")])
    return t, d


def test_user_template_dir_overrides_default(tmp_path):
    tpl_dir = tmp_path / "mytpl"
    tpl_dir.mkdir()
    (tpl_dir / "default_th.md.j2").write_text("# CUSTOM: {{ title }}\n", encoding="utf-8")
    t, d = _doc_and_transcript()
    out = render(t, d, video_id="v", source_filename="v.mp4",
                 provider_id="mock", model_id="m", user_template_dir=str(tpl_dir))
    assert out.startswith("# CUSTOM:")


def test_missing_user_template_dir_raises(tmp_path):
    t, d = _doc_and_transcript()
    with pytest.raises(ExportFailed):
        render(t, d, video_id="v", source_filename="v.mp4",
               provider_id="mock", model_id="m",
               user_template_dir=str(tmp_path / "nope"))


def test_fingerprint_changes_with_length_preset():
    from app.core.pipeline import config_fingerprint

    cfg = AppConfig()
    cfg.summary_length_preset = "medium"
    fp1 = config_fingerprint(cfg, "small")
    cfg.summary_length_preset = "short"
    fp2 = config_fingerprint(cfg, "small")
    assert fp1 != fp2


def test_fingerprint_changes_with_user_template(tmp_path):
    from app.core.pipeline import config_fingerprint

    tpl = tmp_path / "t"
    tpl.mkdir()
    (tpl / "default_th.md.j2").write_text("v1", encoding="utf-8")
    cfg = AppConfig(template_dir=str(tpl))
    fp1 = config_fingerprint(cfg, "small")
    (tpl / "default_th.md.j2").write_text("v2", encoding="utf-8")
    fp2 = config_fingerprint(cfg, "small")
    assert fp1 != fp2  # template edit invalidates cache (T304)
