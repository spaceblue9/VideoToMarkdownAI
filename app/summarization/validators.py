"""Validators — ตรวจ structured output จาก LLM เทียบกับ transcript จริง.

หลัก: AI ต้องอ้าง segment ID เท่านั้น; start_seconds ต้อง derive จาก segment;
reject/repair เนื้อหาที่แต่งขึ้น (invented timestamps, out-of-range ids)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core.models import UNCERTAIN_MARKER, Chapter, Transcript


@dataclass
class ValidationResult:
    chapters: list[Chapter] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)  # unsupported assertions logged for review


def validate_chapters(doc: dict, transcript: Transcript) -> ValidationResult:
    """Validate + repair a chapters JSON doc against the real transcript."""
    result = ValidationResult()
    raw_chapters = doc.get("chapters")
    if not isinstance(raw_chapters, list) or not raw_chapters:
        raise ValueError("chapters JSON ไม่มีรายการ chapters ที่ valid")

    by_id = {s.id: s for s in transcript.segments}
    if not by_id:
        raise ValueError("transcript ว่างเปล่า — ไม่มี segment ให้สร้างบท")

    prev_end_id = -1
    for idx, ch in enumerate(raw_chapters):
        if not isinstance(ch, dict):
            result.warnings.append(f"chapter #{idx}: ไม่ใช่ object — ข้าม")
            result.dropped.append({"chapter_index": idx, "reason": "not_object"})
            continue
        title = str(ch.get("title", "")).strip()
        summary = str(ch.get("summary", "")).strip()
        try:
            start_id = int(ch["start_segment_id"])
            end_id = int(ch["end_segment_id"])
        except (KeyError, TypeError, ValueError):
            result.warnings.append(f"chapter '{title or idx}': segment id ไม่ถูกต้อง — ต้องตรวจสอบ")
            result.dropped.append({"chapter_index": idx, "title": title, "reason": "bad_segment_ids"})
            continue

        if start_id not in by_id or end_id not in by_id:
            result.warnings.append(
                f"chapter '{title}': อ้าง segment id ที่ไม่มีจริง ({start_id}-{end_id}) — ตัดออก"
            )
            result.dropped.append({"chapter_index": idx, "title": title, "reason": "unknown_segment_ids",
                                   "start_segment_id": start_id, "end_segment_id": end_id})
            continue
        if start_id > end_id:
            result.warnings.append(f"chapter '{title}': start > end — สลับให้")
            start_id, end_id = end_id, start_id
        if start_id <= prev_end_id:
            result.warnings.append(
                f"chapter '{title}': ไม่เรียงลำดับเวลา (ทับบทก่อนหน้า) — ต้องตรวจสอบ"
            )
            result.dropped.append({"chapter_index": idx, "title": title, "reason": "out_of_order"})
            continue
        if not title:
            title = f"บทที่ {idx + 1}"
            result.warnings.append(f"chapter #{idx}: ไม่มีชื่อ — ใช้ชื่อชั่วคราว")
        if not summary:
            summary = UNCERTAIN_MARKER
            result.warnings.append(f"chapter '{title}': summary ว่าง — ใส่ marker ตรวจสอบ")

        seg_s, seg_e = by_id[start_id], by_id[end_id]
        key_points = [str(x).strip() for x in ch.get("key_points", []) if str(x).strip()]
        examples = [str(x).strip() for x in ch.get("examples", []) if str(x).strip()]
        uncertainty = [str(x).strip() for x in ch.get("uncertainty", []) if str(x).strip()]
        # derive times from verified segments (never from model-invented numbers)
        chapter = Chapter(
            title=title,
            start_segment_id=seg_s.id,
            end_segment_id=seg_e.id,
            summary=summary,
            key_points=key_points,
            examples=examples,
            uncertainty=uncertainty,
        )
        result.chapters.append(chapter)
        prev_end_id = end_id

    # coverage check
    covered = set()
    for c in result.chapters:
        covered.update(range(c.start_segment_id, c.end_segment_id + 1))
    missing = sorted(set(by_id) - covered)
    if missing and result.chapters:
        first, last = missing[0], missing[-1]
        result.warnings.append(
            f"coverage ไม่ครบ: segment {first}..{last} ({len(missing)} ส่วน) ไม่อยู่ในบทใด — ควรตรวจ"
        )
    if not result.chapters:
        raise ValueError("ไม่มีบทที่ผ่านการ validate ทั้งหมด — ดู warnings")
    return result


def validate_overview(doc: dict) -> dict:
    """Sanitize overview doc; keep only known keys with correct types."""
    out = {
        "overview": str(doc.get("overview", "")).strip(),
        "takeaways": [str(x).strip() for x in doc.get("takeaways", []) if str(x).strip()],
        "glossary": [],
        "limitations": [str(x).strip() for x in doc.get("limitations", []) if str(x).strip()],
        "review_questions": [str(x).strip() for x in doc.get("review_questions", []) if str(x).strip()],
    }
    for g in doc.get("glossary", []) or []:
        if isinstance(g, dict) and g.get("term") and g.get("definition"):
            out["glossary"].append({"term": str(g["term"]).strip(), "definition": str(g["definition"]).strip()})
        # incomplete glossary entries are dropped silently — `limitations` is a
        # user-facing content field, not a place for data-quality warnings
    if not out["overview"]:
        out["overview"] = UNCERTAIN_MARKER
    return out
