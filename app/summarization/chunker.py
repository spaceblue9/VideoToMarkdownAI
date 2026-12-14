"""Token-aware chunking preserving segment references.

- แบ่งตามจำนวน segment + ข้อความยาวเกิน budget
- ไม่ตัดกลาง segment (ยกเว้น segment เดียวที่ยาวเกิน budget — ตัดที่ประโยค)
- overlap ขอบด้วย segment ตาม config
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core.models import Segment


@dataclass
class Chunk:
    index: int
    segments: list[Segment]

    @property
    def start(self) -> float:
        return self.segments[0].start if self.segments else 0.0

    @property
    def end(self) -> float:
        return self.segments[-1].end if self.segments else 0.0

    def to_prompt_text(self) -> str:
        """Lines like [id=12 t=320.1-329.5] text — model ต้องอ้างอิง id เท่านั้น."""
        lines = []
        for s in self.segments:
            text = s.text.replace("\n", " ").strip()
            lines.append(f"[id={s.id} t={s.start:.1f}-{s.end:.1f}] {text}")
        return "\n".join(lines)


def _approx_tokens(text: str) -> int:
    """Conservative approximation: CJK/Thai chars ~1 token each, latin ~4 chars/token."""
    tokens = 0
    latin_buf = 0
    for ch in text:
        if ch.isascii() and (ch.isalnum() or ch == " "):
            latin_buf += 1
        else:
            if latin_buf:
                tokens += max(1, latin_buf // 4)
                latin_buf = 0
            tokens += 1
    if latin_buf:
        tokens += max(1, latin_buf // 4)
    return tokens


def chunk_segments(
    segments: list[Segment],
    *,
    max_chars: int = 12000,
    max_tokens: int | None = None,
    overlap_segments: int = 2,
) -> list[Chunk]:
    if not segments:
        return []
    if max_tokens is None:
        # ~2 chars per token conservative for Thai+English mix
        max_tokens = max(512, max_chars // 2)

    chunks: list[Chunk] = []
    current: list[Segment] = []
    current_len = 0
    current_tokens = 0

    def flush():
        nonlocal current, current_len, current_tokens
        if current:
            chunks.append(Chunk(index=len(chunks), segments=list(current)))
            # overlap: carry tail segments
            tail = current[-overlap_segments:] if overlap_segments > 0 else []
            current = list(tail)
            current_len = sum(len(s.text) for s in current)
            current_tokens = _approx_tokens("\n".join(s.text for s in current))

    for seg in segments:
        seg_len = len(seg.text)
        seg_tokens = _approx_tokens(seg.text)
        # oversized single segment: hard split at sentence-ish boundary
        if seg_len > max_chars and not current:
            pieces = _split_long_text(seg, max_chars)
            for piece in pieces:
                chunks.append(
                    Chunk(index=len(chunks), segments=[Segment(seg.id, seg.start, seg.end, piece)])
                )
            continue
        if current and (current_len + seg_len > max_chars or current_tokens + seg_tokens > max_tokens):
            flush()
        current.append(seg)
        current_len += seg_len
        current_tokens += seg_tokens
    flush()
    return chunks


def _split_long_text(seg: Segment, max_chars: int) -> list[str]:
    text = seg.text
    pieces: list[str] = []
    while len(text) > max_chars:
        cut = text.rfind(" ", 0, max_chars)
        if cut <= 0:
            cut = text.rfind("\n", 0, max_chars)
        if cut <= 0:
            cut = max_chars
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        pieces.append(text)
    return [p for p in pieces if p]
