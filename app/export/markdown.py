"""Markdown renderer + atomic export + YAML frontmatter."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

import yaml

from ..core.errors import OutputExists
from ..core.models import UNCERTAIN_MARKER, ChaptersDoc, Segment, Transcript, format_timestamp
from .link_builder import build_link, escape_markdown_text
from .template_loader import render_markdown

UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(stem: str, video_id: str = "", max_len: int = 80) -> str:
    cleaned = UNSAFE_FILENAME_RE.sub("_", stem).strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned) or "video"
    if video_id:
        suffix = f"_{video_id[-12:]}"
        base = cleaned[: max_len - len(suffix)]
        return base + suffix
    return cleaned[:max_len]


# Scripts flagged by scripts/check_encoding.py as garble suspects. The live model
# (Qwen via Open WebUI) was observed leaking CJK/Cyrillic into Thai output, so
# AI text is stripped of these ranges at export time (defense in depth).
GARBLE_RANGE_RE = re.compile(
    r"[\u4e00-\u9fff\u3400-\u4dbf\uac00-\ud7af]"  # CJK + Hangul
    r"|[\u01a0-\u01bf\u1e00-\u1eff]"              # Vietnamese-only latin ext
    r"|[\u0400-\u04ff]"                           # Cyrillic
    r"|[\u0370-\u03ff]"                           # Greek
)


def sanitize_ai_text(text: str) -> str:
    """Treat AI output as untrusted: strip HTML tags/control chars/garble scripts; keep plain text."""
    import re as _re

    text = GARBLE_RANGE_RE.sub("", text)               # CJK/Cyrillic/Greek/Vietnamese garble
    text = _re.sub(r"<[^>]{0,200}>", "", text)          # html/xml tags
    text = _re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)  # control chars
    text = _re.sub(r"  +", " ", text)                  # collapse gaps left by removals
    return text.strip()


def _evidence_ctx(ev) -> dict:
    """ChapterEvidence -> template ctx. description already sanitized at merge/analyzer
    time; sanitize again here (defense in depth) but NEVER leak source_path."""
    return {
        "time_display": ev.time_display,
        "description": sanitize_ai_text(ev.description),
        "ref": ev.image_ref,
        "needs_review": ev.needs_review,
        "contains_code": ev.contains_code,
        "marker": UNCERTAIN_MARKER if ev.needs_review else "",
    }


def build_context(
    *,
    transcript: Transcript,
    doc: ChaptersDoc,
    video_id: str,
    source_filename: str,
    provider_id: str,
    model_id: str,
    tags: list[str] | None = None,
    warnings: list[str] | None = None,
    dropped: list[dict] | None = None,
    chapter_times: dict[int, float] | None = None,
    evidence_by_chapter: dict[int, list] | None = None,
    unmatched_frames: list | None = None,
) -> dict:
    """chapter_times: {chapter_index: start_seconds} — derived from segments upstream.

    evidence_by_chapter / unmatched_frames: T403 merge result (ChapterEvidence objects);
    image_ref already filled by export.assets.export_frame_assets before render.
    """
    now = datetime.now().astimezone()
    evidence_by_chapter = evidence_by_chapter or {}
    chapters_ctx = []
    for i, ch in enumerate(doc.chapters):
        start_s = (chapter_times or {}).get(i)
        evidence = evidence_by_chapter.get(i, [])
        chapters_ctx.append(
            {
                "title": sanitize_ai_text(ch.title),
                "summary": sanitize_ai_text(ch.summary),
                "key_points": [sanitize_ai_text(x) for x in ch.key_points],
                "examples": [sanitize_ai_text(x) for x in ch.examples],
                "uncertainty": [sanitize_ai_text(x) for x in ch.uncertainty],
                "start_segment_id": ch.start_segment_id,
                "end_segment_id": ch.end_segment_id,
                "start_seconds": start_s,
                "time_display": format_timestamp(start_s) if start_s is not None else "??:??:??",
                "link": build_link(video_id, start_s) if start_s is not None else "",
                "index": i,
                "evidence": [_evidence_ctx(ev) for ev in evidence],
            }
        )
    raw_title = Path(source_filename).stem
    front = {
        "title": raw_title,  # raw stem — YAML-safe (safe_dump quotes as needed)
        "source_video_id": video_id,
        "source_video_filename": source_filename,
        "duration_seconds": round(transcript.duration_seconds),
        "language": transcript.language or "",
        "summary_provider": provider_id,
        "summary_model": model_id,
        "generated_at": now.isoformat(timespec="seconds"),
        "tags": tags or [],
    }
    return {
        "frontmatter_yaml": yaml.safe_dump(front, allow_unicode=True, sort_keys=False).strip(),
        "frontmatter": front,
        "title": escape_markdown_text(raw_title),  # markdown-escaped for the heading
        "overview": sanitize_ai_text(doc.overview),
        "takeaways": [sanitize_ai_text(x) for x in doc.takeaways],
        "glossary": [
            {"term": sanitize_ai_text(str(g.get("term", ""))), "definition": sanitize_ai_text(str(g.get("definition", "")))}
            for g in doc.glossary
        ],
        "limitations": [sanitize_ai_text(x) for x in doc.limitations],
        "review_questions": [sanitize_ai_text(x) for x in doc.review_questions],
        "chapters": chapters_ctx,
        "warnings": warnings or [],
        "dropped": dropped or [],
        "segment_count": len(transcript.segments),
        "unmatched_frames": [_evidence_ctx(ev) for ev in (unmatched_frames or [])],
    }


def derive_chapter_times(doc: ChaptersDoc, segments: list[Segment]) -> dict[int, float]:
    """Map chapter index -> start seconds from the FIRST verified segment. Never invented."""
    by_id = {s.id: s for s in segments}
    times: dict[int, float] = {}
    for i, ch in enumerate(doc.chapters):
        seg = by_id.get(ch.start_segment_id)
        if seg is not None:
            times[i] = seg.start
    return times


def render(transcript: Transcript, doc: ChaptersDoc, *, video_id: str, source_filename: str,
           provider_id: str, model_id: str, tags: list[str] | None = None,
           warnings: list[str] | None = None, dropped: list[dict] | None = None,
           template_name: str = "default_th.md.j2", user_template_dir: str | None = None,
           evidence_by_chapter: dict[int, list] | None = None,
           unmatched_frames: list | None = None) -> str:
    times = derive_chapter_times(doc, transcript.segments)
    ctx = build_context(
        transcript=transcript, doc=doc, video_id=video_id, source_filename=source_filename,
        provider_id=provider_id, model_id=model_id, tags=tags, warnings=warnings, dropped=dropped,
        chapter_times=times, evidence_by_chapter=evidence_by_chapter,
        unmatched_frames=unmatched_frames,
    )
    return render_markdown(ctx, template_name=template_name, user_template_dir=user_template_dir)


def atomic_write_text(path: str | Path, content: str, *, overwrite: bool = False) -> Path:
    """Temp file + rename; never overwrite existing output without explicit confirmation."""
    p = Path(path)
    if p.exists() and not overwrite:
        raise OutputExists(f"มีไฟล์อยู่แล้ว: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, p)
    return p


def export_manifest(video_id: str, file_path: str | Path, sha256_hex: str | None,
                    output_md: str | Path) -> Path:
    """video_links.json — portability manifest (blueprint 6.4)."""
    p = Path(output_md)
    manifest = {
        "video_id": video_id,
        "relative_path": str(Path(file_path).name),
        "checksum": sha256_hex,
        "markdown": p.name,
    }
    out = p.parent / "video_links.json"
    data = {}
    if out.exists():
        try:
            data = json.loads(out.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    if not isinstance(data, list):
        data = []
    data = [m for m in data if m.get("video_id") != video_id]
    data.append(manifest)
    atomic_write_text(out, json.dumps(data, ensure_ascii=False, indent=2), overwrite=True)
    return out


def content_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
