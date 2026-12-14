"""Summarizer — hierarchical summarization pipeline (chunk -> chapters -> overview).

- async; ใช้ provider interface
- JSON repair: bounded retry (schema-validated), fail gracefully
- ทุก chapter time ถูก derive จาก segment จริงเท่านั้น
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core.errors import ProviderConfigError, ResponseFormatError
from ..core.models import ChaptersDoc, Transcript
from .chunker import chunk_segments
from .prompts import chapter_user_prompt, chunk_system_prompt, overview_user_prompt
from .validators import validate_chapters, validate_overview

MAX_JSON_RETRIES = 2


@dataclass
class SummarizeResult:
    doc: ChaptersDoc
    warnings: list[str]
    dropped: list[dict]
    provider_id: str
    model_id: str


class Summarizer:
    def __init__(self, provider, *, max_chunk_chars: int = 12000, overlap_segments: int = 2,
                 length_preset: str = "medium"):
        self.provider = provider
        self.max_chunk_chars = max_chunk_chars
        self.overlap_segments = overlap_segments
        self.length_preset = length_preset

    async def run(self, transcript: Transcript, *, progress_callback=None) -> SummarizeResult:
        if not transcript.segments:
            raise ProviderConfigError("transcript ว่าง — ไม่สามารถสรุปได้ (ห้ามสร้างสรุปมโน)")
        chunks = chunk_segments(
            transcript.segments, max_chars=self.max_chunk_chars,
            overlap_segments=self.overlap_segments,
        )
        warnings: list[str] = []
        dropped: list[dict] = []
        all_chapters = []
        prev_end_id = -1

        for ci, chunk in enumerate(chunks):
            user_prompt = chapter_user_prompt(chunk.to_prompt_text(), self.length_preset)
            raw = await self._generate_json(
                system=chunk_system_prompt(), user=user_prompt, tag="CHAPTERS_JSON"
            )
            vr = validate_chapters(raw, transcript)
            warnings.extend(vr.warnings)
            dropped.extend(vr.dropped)
            for ch in vr.chapters:
                if ch.start_segment_id <= prev_end_id:
                    warnings.append(
                        f"chapter overlap ข้าม chunk (id {ch.start_segment_id} <= {prev_end_id}) — ปรับขอบ"
                    )
                    continue
                all_chapters.append(ch)
                prev_end_id = ch.end_segment_id
            if progress_callback:
                progress_callback((ci + 1) / max(1, len(chunks)))

        # overview from validated chapter summaries only
        chapters_text = "\n".join(
            f"### {c.title} (segments {c.start_segment_id}-{c.end_segment_id})\n"
            f"สรุป: {c.summary}\nประเด็น: {'; '.join(c.key_points)}"
            for c in all_chapters
        )
        overview_raw = await self._generate_json(
            system=chunk_system_prompt(), user=overview_user_prompt(chapters_text), tag="OVERVIEW_JSON"
        )
        overview = validate_overview(overview_raw)

        doc = ChaptersDoc(
            chapters=all_chapters,
            overview=overview["overview"],
            takeaways=overview["takeaways"],
            glossary=overview["glossary"],
            limitations=overview["limitations"],
            review_questions=overview["review_questions"],
        )
        return SummarizeResult(
            doc=doc,
            warnings=warnings,
            dropped=dropped,
            provider_id=str(getattr(self.provider, "id", "unknown")),
            model_id=str(getattr(getattr(self.provider, "config", None), "model_id", "") or ""),
        )

    async def _generate_json(self, *, system: str, user: str, tag: str) -> dict:
        from ..providers.base import extract_json

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        last_err: Exception | None = None
        for _ in range(MAX_JSON_RETRIES + 1):
            text = await self.provider.generate("", messages, temperature=0.2)
            try:
                return extract_json(text)
            except Exception as e:  # bounded repair: retry, then fail gracefully
                last_err = e
        raise ResponseFormatError(f"JSON ไม่ถูกต้องหลัง retry ({tag}): {last_err}")
