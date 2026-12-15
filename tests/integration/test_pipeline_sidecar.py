"""A1 (Round 1): pipeline ต้องเขียน transcript sidecar ข้าง .md เสมอ.

เหตุผล: artifact transcript_json อยู่ใน temp ถูกลบตอนจบงาน → แท็บ Transcript
ในหน้า Completed ต้องการไฟล์ถาวร (<stem>.transcript.json) ถึงจะเปิดได้.
STT stub เหมือน test_pipeline_e2e (fixture เป็น synthetic tone — ไม่มีเสียงพูด).
"""
from __future__ import annotations

import json

import pytest

from app.core.models import Segment, Transcript
from app.core.pipeline import run_pipeline
from app.providers.mock import MockProvider
from app.storage.job_repository import JobRepository

SEGMENTS = [
    Segment(0, 0.0, 1.25, "สวัสดี"),
    Segment(1, 1.25, 2.5, "ทดสอบระบบ"),
]


class StubWhisperEngine:
    def __init__(self, options=None):
        self.options = options

    def transcribe(self, audio_path, *, video_id, duration_seconds,
                   progress_callback=None, cancel_check=None):
        return Transcript(video_id=video_id, duration_seconds=duration_seconds,
                          language="th", segments=list(SEGMENTS))


@pytest.fixture
def stub_stt(monkeypatch):
    monkeypatch.setattr("app.core.pipeline.WhisperEngine", StubWhisperEngine)


def test_pipeline_writes_transcript_sidecar(sample_video, cfg, db, stub_stt):
    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db,
                          provider=MockProvider())
    sidecar = result.output_md.parent / f"{result.output_md.stem}.transcript.json"
    assert sidecar.exists()
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    t = Transcript.from_dict(data)  # schema เดิม — อ่านกลับได้
    assert [s.text for s in t.segments] == ["สวัสดี", "ทดสอบระบบ"]
    assert t.video_id == result.video_id
    # artifact ถูกบันทึกด้วย (ตรวจย้อนหลังได้ว่า sidecar เป็นของ job ไหน)
    kinds = {a.kind for a in JobRepository(db).artifacts(result.job_id)}
    assert "transcript_sidecar" in kinds
