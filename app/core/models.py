"""Domain models + JSON schema (versioned) สำหรับ transcript/chapter/summary."""
from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

# ---------------------------------------------------------------------------
# IDs
# ---------------------------------------------------------------------------
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def new_video_id() -> str:
    return "vid_" + uuid.uuid4().hex[:20]


def new_job_id() -> str:
    return "job_" + uuid.uuid4().hex[:20]


def new_artifact_id() -> str:
    return "art_" + uuid.uuid4().hex[:20]


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
@dataclass
class VideoRecord:
    video_id: str
    file_path: str
    file_size: int
    file_mtime_ns: int
    sha256: str | None = None
    title: str | None = None
    duration_seconds: float | None = None
    language: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)


JOB_STATES = (
    "queued", "probing", "extracting", "transcribing", "summarizing",
    "rendering", "completed", "failed", "cancelled", "paused",
)


@dataclass
class JobRecord:
    job_id: str
    video_id: str
    state: str = "queued"
    progress: float = 0.0
    provider_id: str | None = None
    model_id: str | None = None
    config_fingerprint: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    output_path: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def assert_state(self) -> None:
        if self.state not in JOB_STATES:
            raise ValueError(f"invalid job state {self.state!r}")


@dataclass
class ArtifactRecord:
    artifact_id: str
    job_id: str
    kind: str  # transcript_json | chapter_json | markdown | audio_wav
    path: str
    checksum: str | None = None
    created_at: str = field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Transcript / chapters (schema_version = 1)
# ---------------------------------------------------------------------------
TRANSCRIPT_SCHEMA_VERSION = 1
CHAPTER_SCHEMA_VERSION = 1


@dataclass
class Segment:
    id: int
    start: float
    end: float
    text: str
    # บั๊ก #43: confidence จาก STT (faster-whisper) — ใช้ gate ฝั่ง Record;
    # ไม่ serialize ใน sidecar (schema v1 คงที่) และ default None = ข้าม gate
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    # บั๊ก #44: gzip compression ratio ของข้อความ (ซ้ำ -> compress ง่าย = ค่าสูง)
    compression_ratio: float | None = None


@dataclass
class Transcript:
    video_id: str
    duration_seconds: float
    language: str
    segments: list[Segment] = field(default_factory=list)
    # บั๊ก #46: ความมั่นใจของการ detect ภาษา (faster-whisper info.language_probability;
    # เมื่อบังคับภาษาไว้ = 1.0) — ให้ gate ฝั่ง Record ใช้ตัดสินใจล็อกภาษา;
    # ไม่ serialize ใน sidecar (schema v1 คงที่) และ default None = engine ไม่รายงาน
    language_probability: float | None = None

    def to_dict(self) -> dict:
        return {
            "schema_version": TRANSCRIPT_SCHEMA_VERSION,
            "video_id": self.video_id,
            "duration_seconds": self.duration_seconds,
            "language": self.language,
            "segments": [
                {"id": s.id, "start": s.start, "end": s.end, "text": s.text} for s in self.segments
            ],
        }

    @classmethod
    def from_dict(cls, d: dict) -> Transcript:
        if d.get("schema_version") != TRANSCRIPT_SCHEMA_VERSION:
            raise ValueError(f"unsupported transcript schema_version={d.get('schema_version')}")
        segs = [Segment(id=int(s["id"]), start=float(s["start"]), end=float(s["end"]), text=str(s["text"]))
                for s in d.get("segments", [])]
        return cls(video_id=str(d["video_id"]), duration_seconds=float(d["duration_seconds"]),
                   language=str(d.get("language", "")), segments=segs)

    def validate(self) -> None:
        """Segments ต้องเรียง asc, เวลาไม่ลบ, ไม่เกิน duration (ความคลาด 0.5s), id ต่อเนื่อง."""
        prev_end = -1.0
        for i, s in enumerate(self.segments):
            if s.id != i:
                raise ValueError(f"segment id ไม่ต่อเนื่องที่ index {i}: got {s.id}")
            if not (math.isfinite(s.start) and math.isfinite(s.end)):
                raise ValueError(f"segment {s.id}: start/end ไม่ใช่จำนวนจำกัด")
            if s.start < 0 or s.end < s.start:
                raise ValueError(f"segment {s.id}: เวลาไม่ถูกต้อง start={s.start} end={s.end}")
            if s.end > self.duration_seconds + 0.5:
                raise ValueError(f"segment {s.id}: end เกิน duration")
            if s.start < prev_end - 0.01:
                raise ValueError(f"segment {s.id}: ไม่เรียงเวลา (overlapping ย้อนหลัง)")
            prev_end = s.end


@dataclass
class Chapter:
    title: str
    start_segment_id: int
    end_segment_id: int
    summary: str
    key_points: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    uncertainty: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "start_segment_id": self.start_segment_id,
            "end_segment_id": self.end_segment_id,
            "summary": self.summary,
            "key_points": self.key_points,
            "examples": self.examples,
            "uncertainty": self.uncertainty,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Chapter:
        return cls(
            title=str(d["title"]),
            start_segment_id=int(d["start_segment_id"]),
            end_segment_id=int(d["end_segment_id"]),
            summary=str(d["summary"]),
            key_points=[str(x) for x in d.get("key_points", [])],
            examples=[str(x) for x in d.get("examples", [])],
            uncertainty=[str(x) for x in d.get("uncertainty", [])],
        )


@dataclass
class ChaptersDoc:
    chapters: list[Chapter] = field(default_factory=list)
    overview: str = ""
    takeaways: list[str] = field(default_factory=list)
    glossary: list[dict] = field(default_factory=list)  # [{"term":..., "definition":...}]
    limitations: list[str] = field(default_factory=list)
    review_questions: list[str] = field(default_factory=list)  # T406: คำถามทบทวนก่อนดูซ้ำ

    def to_dict(self) -> dict:
        return {
            "schema_version": CHAPTER_SCHEMA_VERSION,
            "chapters": [c.to_dict() for c in self.chapters],
            "overview": self.overview,
            "takeaways": self.takeaways,
            "glossary": self.glossary,
            "limitations": self.limitations,
            "review_questions": self.review_questions,
        }

    @classmethod
    def from_dict(cls, d: dict) -> ChaptersDoc:
        if d.get("schema_version") != CHAPTER_SCHEMA_VERSION:
            raise ValueError(f"unsupported chapter schema_version={d.get('schema_version')}")
        return cls(
            chapters=[Chapter.from_dict(c) for c in d.get("chapters", [])],
            overview=str(d.get("overview", "")),
            takeaways=[str(x) for x in d.get("takeaways", [])],
            glossary=[dict(g) for g in d.get("glossary", [])],
            limitations=[str(x) for x in d.get("limitations", [])],
            review_questions=[str(x) for x in d.get("review_questions", [])],
        )


UNCERTAIN_MARKER = "[ต้องตรวจสอบจากวิดีโอ]"


def format_timestamp(seconds: float) -> str:
    """HH:MM:SS (รองรับ >24h)."""
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("timestamp ไม่ถูกต้อง")
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
