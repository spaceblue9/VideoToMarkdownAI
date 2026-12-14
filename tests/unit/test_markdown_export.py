"""Markdown export + link builder tests (T113, AC-04)."""
from __future__ import annotations

import pytest

from app.core.errors import OutputExists
from app.core.models import Chapter, ChaptersDoc, Segment, Transcript, format_timestamp
from app.export import markdown as md
from app.export.link_builder import build_link, escape_markdown_text


def make_transcript():
    segs = [Segment(id=i, start=i * 60.0, end=i * 60.0 + 55.0, text=f"ข้อความบทที่ {i}")
            for i in range(6)]
    return Transcript(video_id="vid_abc123", duration_seconds=360.0, language="th", segments=segs)


def make_doc():
    return ChaptersDoc(
        chapters=[
            Chapter(title="การติดตั้ง", start_segment_id=0, end_segment_id=2,
                    summary="สรุปการติดตั้ง", key_points=["จุด 1"], examples=["code"],
                    uncertainty=[]),
            Chapter(title="การใช้งาน [จริง]", start_segment_id=3, end_segment_id=5,
                    summary="สรุปการใช้งาน", key_points=["จุด 2"]),
        ],
        overview="ภาพรวมทดสอบ <script>alert(1)</script>",
        takeaways=["ข้อ 1"],
        glossary=[{"term": "REST", "definition": "สถาปัตยกรรมเว็บ"}],
        limitations=["เสียงบางช่วงไม่ชัด"],
    )


def test_format_timestamp():
    assert format_timestamp(0) == "00:00:00"
    assert format_timestamp(1110) == "00:18:30"
    assert format_timestamp(3661) == "01:01:01"
    assert format_timestamp(90061) == "25:01:01"  # >24h
    with pytest.raises(ValueError):
        format_timestamp(-1)
    with pytest.raises(ValueError):
        format_timestamp(float("nan"))


def test_build_link_valid():
    link = build_link("vid_001", 1110.4)
    assert link == "videomd://open?id=vid_001&t=1110"


@pytest.mark.parametrize("bad_id", ["", "../etc", "vid id", "vid;rm", "a" * 81, "vid?x"])
def test_build_link_rejects_bad_ids(bad_id):
    with pytest.raises(ValueError):
        build_link(bad_id, 10)


@pytest.mark.parametrize("bad_t", [-1, float("nan"), float("inf")])
def test_build_link_rejects_bad_t(bad_t):
    with pytest.raises(ValueError):
        build_link("vid_001", bad_t)


def test_escape_markdown_text():
    assert escape_markdown_text("a[b]c") == r"a\[b\]c"
    assert escape_markdown_text("x\ny") == "x y"
    assert escape_markdown_text("#") == r"\#"


def test_safe_filename():
    assert md.safe_filename('a<b>:c|d?"e*f/g\\h') == "a_b__c_d__e_f_g_h"
    assert md.safe_filename("", "vid_x") == "video_vid_x"
    name = md.safe_filename("ชื่อไทยยาวมาก " * 10, "vid_0123456789abcdef")
    assert len(name) <= 80
    assert "/" not in name and "\\" not in name


def test_derive_chapter_times_from_segments():
    t = make_transcript()
    doc = make_doc()
    times = md.derive_chapter_times(doc, t.segments)
    assert times[0] == 0.0     # segment 0 start
    assert times[1] == 180.0   # segment 3 start
    # never invented: unknown id -> absent
    doc2 = ChaptersDoc(chapters=[Chapter("x", 999, 1000, "s")])
    assert md.derive_chapter_times(doc2, t.segments) == {}


def test_render_contains_real_timestamp_links(tmp_path):
    t = make_transcript()
    doc = make_doc()
    out = md.render(
        t, doc, video_id=t.video_id, source_filename=" lec.mp4 ",
        provider_id="mock", model_id="m1",
    )
    assert out.startswith("---")
    assert "source_video_id: vid_abc123" in out
    # links derived from segment starts (0 and 180)
    assert "videomd://open?id=vid_abc123&t=0" in out
    assert "videomd://open?id=vid_abc123&t=180" in out
    assert "00:00:00" in out and "00:03:00" in out
    # untrusted HTML stripped
    assert "<script>" not in out
    assert "REST" in out and "สถาปัตยกรรมเว็บ" in out


def test_render_no_invented_times_when_segment_missing():
    t = make_transcript()
    doc = ChaptersDoc(chapters=[Chapter("มโน", 999, 1000, "s")], overview="o")
    # derive returns {} for unknown -> render should not crash but chapter has no valid link
    times = md.derive_chapter_times(doc, t.segments)
    assert times == {}


def test_atomic_write_and_no_overwrite(tmp_path):
    p = tmp_path / "out.md"
    md.atomic_write_text(p, "hello")
    assert p.read_text(encoding="utf-8") == "hello"
    with pytest.raises(OutputExists):
        md.atomic_write_text(p, "overwrite")
    md.atomic_write_text(p, "overwrite", overwrite=True)
    assert p.read_text(encoding="utf-8") == "overwrite"
    # no temp files left
    assert not list(tmp_path.glob("*.tmp"))


def test_export_manifest(tmp_path):
    p = tmp_path / "vid.md"
    p.write_text("x")
    m = md.export_manifest("vid_1", tmp_path / "movie.mp4", "abc123", p)
    import json

    data = json.loads(m.read_text(encoding="utf-8"))
    assert isinstance(data, list) and data[0]["video_id"] == "vid_1"
    assert data[0]["checksum"] == "abc123"
    assert data[0]["relative_path"] == "movie.mp4"


def test_frontmatter_title_is_yaml_safe_heading_is_escaped():
    """Regression: frontmatter title must be raw (YAML-parseable, no backslashes);
    the heading title must be markdown-escaped."""
    import yaml

    t = make_transcript()
    doc = make_doc()
    out = md.render(t, doc, video_id=t.video_id, source_filename="lesson_01_setup.mp4",
                    provider_id="mock", model_id="m1")
    fm_text = out.split("---")[1]
    fm = yaml.safe_load(fm_text)
    assert fm["title"] == "lesson_01_setup"          # raw — parses back exactly
    assert "\\" not in fm_text                        # no markdown escapes in YAML
    assert "# lesson\\_01\\_setup" in out             # heading IS escaped
    # footer: single well-formed italic span, no stray '*' before ", generated:"
    footer = [ln for ln in out.splitlines() if ln.startswith("*สร้างโดย")][0]
    assert "*, generated:" not in footer
    assert footer.count("*") == 2
    # footer: backticks must be balanced (no ``` runs from template tag bugs)
    assert "``" not in footer
    assert footer.count("`") % 2 == 0


def test_footer_no_double_backtick_when_model_set():
    """Regression: live Open WebUI run rendered `openwebui`` (double backtick)
    because the template had a stray backtick inside the {% if %} block."""
    t = make_transcript()
    doc = make_doc()
    out = md.render(t, doc, video_id=t.video_id, source_filename="v.mp4",
                    provider_id="openwebui", model_id="vllm/Qwen/Qwen4-35B-A3B-FP8")
    footer = [ln for ln in out.splitlines() if ln.startswith("*สร้างโดย")][0]
    assert "``" not in footer
    assert "provider: `openwebui`, model: `vllm/Qwen/Qwen4-35B-A3B-FP8`" in footer
    assert footer.count("`") % 2 == 0


def test_sanitize_ai_text_strips_garble_scripts():
    # live Qwen model was observed leaking CJK/Cyrillic into Thai output
    # (escapes keep this test file ASCII-clean for scripts/check_encoding.py)
    dirty = "เนื้อหา\u771f\u6b63\u7684ของบทเรียน และ \u044d\u0442\u0438\u043c บางส่วน"
    clean = md.sanitize_ai_text(dirty)
    assert "\u771f" not in clean and "\u044d\u0442\u0438\u043c" not in clean
    assert "เนื้อหา" in clean and "บางส่วน" in clean


def test_sanitize_ai_text_strips_html_and_control():
    dirty = "ผล <script>alert(1)</script> และ \x00\x07 ตัวอักษร"
    clean = md.sanitize_ai_text(dirty)
    assert "<script>" not in clean and "\x00" not in clean and "\x07" not in clean
    assert "ผล" in clean and "ตัวอักษร" in clean


def test_sanitize_ai_text_keeps_normal_thai_english():
    text = "สรุปภาษาไทย + English mix: FFmpeg, Whisper small (int8), 00:12:34"
    assert md.sanitize_ai_text(text) == text
