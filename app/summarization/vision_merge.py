"""T403/T404: merge vision notes with transcript chapters — grounded, no hallucination.

กติกา (gate Phase 4: "visual notes reference actual frames"):
- เฟรมภาพผูกกับบท (chapter) ด้วยเวลาจริงเท่านั้น: t ของเฟรมต้องอยู่ในช่วง
  [start ของ segment แรกของบท, end ของ segment ล่าสุดของบท]
- เฟรมที่ไม่อยู่ตรงช่วงบทใด ->รายการ "unmatched" (แสดงแยก พร้อมคำเตือน)
- ห้ามสร้าง timestamp/คำอธิบายใหม่ — ทุกฟิลด์มาจาก VisionNote ที่ผ่าน analyzer แล้ว
- T404: เฟรมที่มีโค้ด (contains_code) หรือข้อความไม่ชัด (uncertain_spans)
  ต้องได้ label "ต้องตรวจสอบ" + warning พร้อม timestamp ต้นทาง
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core.models import UNCERTAIN_MARKER, Chapter, Transcript, format_timestamp
from .vision import VisionNote


@dataclass
class ChapterEvidence:
    """One frame bound to a chapter (or unmatched). image_ref filled at export (T405)."""

    t_seconds: float
    time_display: str
    description: str
    contains_code: bool = False
    uncertain_spans: list[str] = field(default_factory=list)
    source_path: str = ""         # absolute path of exported frame jpg (T405 input)
    image_ref: str = ""          # relative path or data-URI (T405 export step)
    needs_review: bool = False   # T404: code screenshot or uncertain OCR text

    def to_ctx(self) -> dict:
        return {
            "t_seconds": self.t_seconds,
            "time_display": self.time_display,
            "description": self.description,
            "contains_code": self.contains_code,
            "uncertain_spans": list(self.uncertain_spans),
            "ref": self.image_ref,
            "needs_review": self.needs_review,
            "marker": UNCERTAIN_MARKER if self.needs_review else "",
        }


@dataclass
class VisualMergeResult:
    evidence_by_chapter: dict[int, list[ChapterEvidence]] = field(default_factory=dict)
    unmatched: list[ChapterEvidence] = field(default_factory=list)
    review_warnings: list[str] = field(default_factory=list)  # T404 global warnings


def _chapter_time_range(ch: Chapter, seg_times: dict[int, tuple[float, float]]) -> tuple[float, float] | None:
    rng = seg_times.get(ch.start_segment_id)
    rng_end = seg_times.get(ch.end_segment_id)
    if rng is None or rng_end is None:
        return None
    return rng[0], rng_end[1]


def merge_visual_evidence(
    transcript: Transcript,
    chapters: list[Chapter],
    notes: list[VisionNote],
) -> VisualMergeResult:
    """Bind each vision note to a chapter by REAL time overlap. Never invents links."""
    result = VisualMergeResult()
    if not notes:
        return result

    seg_times: dict[int, tuple[float, float]] = {s.id: (s.start, s.end) for s in transcript.segments}

    for note in notes:
        ev = ChapterEvidence(
            t_seconds=note.t_seconds,
            time_display=format_timestamp(max(0.0, note.t_seconds)),
            description=note.description.strip() or UNCERTAIN_MARKER,
            contains_code=note.contains_code,
            uncertain_spans=list(note.uncertain_spans),
            source_path=note.image_path,
            needs_review=note.contains_code or bool(note.uncertain_spans),
        )
        matched_idx = -1
        for i, ch in enumerate(chapters):
            rng = _chapter_time_range(ch, seg_times)
            if rng is not None and rng[0] <= note.t_seconds <= rng[1]:
                matched_idx = i
                break  # chapters don't overlap; first match wins
        if matched_idx >= 0:
            result.evidence_by_chapter.setdefault(matched_idx, []).append(ev)
        else:
            result.unmatched.append(ev)

        # T404: review warnings carry the source timestamp
        if ev.needs_review:
            reasons = []
            if ev.contains_code:
                reasons.append("มีโค้ดในภาพ — ต้องตรวจทาน")
            if ev.uncertain_spans:
                reasons.append("ข้อความในภาพไม่ชัดเจน")
            result.review_warnings.append(
                f"เฟรมเวลา {ev.time_display}: {' และ '.join(reasons)} "
                f"— {UNCERTAIN_MARKER}"
            )

    # sort evidence within each chapter by time (defensive; notes arrive ordered)
    for idx in result.evidence_by_chapter:
        result.evidence_by_chapter[idx].sort(key=lambda e: e.t_seconds)
    result.unmatched.sort(key=lambda e: e.t_seconds)
    return result
