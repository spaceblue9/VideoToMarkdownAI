"""End-to-end pipeline tests.

Real components: ffprobe, ffmpeg audio extraction, SQLite repositories,
summarizer + validators, Markdown renderer, atomic export.
STT model step is stubbed (fixture is a synthetic tone — no speech);
the real faster-whisper path is covered by test_whisper_real.py.
LLM step uses the deterministic MockProvider (test-only double).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.core.errors import AppError, NoAudioStream, OutputExists
from app.core.models import Segment, Transcript
from app.core.pipeline import _Cancelled, run_pipeline
from app.providers.mock import MockProvider
from app.storage.job_repository import JobRepository
from app.storage.video_repository import VideoRepository

SEGMENTS = [
    Segment(0, 0.0, 1.25, "สวัสดี"),
    Segment(1, 1.25, 2.5, "ทดสอบระบบ"),
    Segment(2, 2.5, 3.75, "ทวนสอบ"),
    Segment(3, 3.75, 5.0, "จบ"),
]


class StubWhisperEngine:
    """Replaces WhisperEngine inside the pipeline; returns a fixed Thai transcript.

    Asserts the WAV really was extracted from the video (real ffmpeg step ran).
    """

    last_wav: Path | None = None

    def __init__(self, options=None):
        self.options = options

    def transcribe(self, audio_path, *, video_id, duration_seconds,
                   progress_callback=None, cancel_check=None):
        StubWhisperEngine.last_wav = Path(audio_path)
        assert Path(audio_path).exists() and Path(audio_path).stat().st_size > 0
        return Transcript(video_id=video_id, duration_seconds=duration_seconds,
                          language="th", segments=list(SEGMENTS))


@pytest.fixture
def stub_stt(monkeypatch):
    StubWhisperEngine.last_wav = None
    monkeypatch.setattr("app.core.pipeline.WhisperEngine", StubWhisperEngine)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_pipeline_end_to_end_mock_provider(sample_video, cfg, db, stub_stt, tmp_path):
    src_hash_before = sha256(sample_video)
    provider = MockProvider()

    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider)

    # --- output markdown exists and is segment-grounded ---
    assert result.output_md.exists()
    assert result.output_md.parent == Path(cfg.output_dir)
    text = result.output_md.read_text(encoding="utf-8")
    assert f"source_video_id: {result.video_id}" in text
    # chapter covers segments 0-1 -> start time derived from segment 0 (0.0s)
    assert f"videomd://open?id={result.video_id}&t=0" in text
    assert "บททดสอบ" in text
    assert "สรุปจาก segment ทดสอบ" in text
    # frontmatter records provenance
    assert "summary_provider: mock" in text
    assert "sample_tone_6s.mp4" in text

    # --- source video untouched (never modified) ---
    assert sha256(sample_video) == src_hash_before

    # --- real audio extraction happened (temp wav existed during run) ---
    assert StubWhisperEngine.last_wav is not None

    # --- job completed; artifacts recorded ---
    jrepo = JobRepository(db)
    job = jrepo.get(result.job_id)
    assert job.state == "completed"
    assert job.output_path == str(result.output_md)
    kinds = {a.kind for a in jrepo.artifacts(result.job_id)}
    assert {"transcript_json", "chapter_json", "markdown"} <= kinds

    # --- portability manifest written next to output ---
    manifest = Path(cfg.output_dir) / "video_links.json"
    assert manifest.exists()
    import json

    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data[0]["video_id"] == result.video_id
    assert data[0]["relative_path"] == "sample_tone_6s.mp4"

    # --- video registered with real metadata ---
    rec = VideoRepository(db).get(result.video_id)
    assert rec is not None and rec.duration_seconds and rec.duration_seconds > 0


def test_pipeline_second_run_refuses_overwrite(sample_video, cfg, db, stub_stt):
    provider = MockProvider()
    r1 = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider)
    first_content = r1.output_md.read_text(encoding="utf-8")

    # re-run without overwrite -> must NOT silently clobber existing output
    with pytest.raises(OutputExists):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider, overwrite=False)
    assert r1.output_md.read_text(encoding="utf-8") == first_content

    # explicit overwrite -> allowed
    r2 = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider, overwrite=True)
    assert r2.output_md == r1.output_md  # same video_id (dedup) -> same file
    assert r2.output_md.read_text(encoding="utf-8")  # still valid content


def test_pipeline_no_audio_marks_job_failed(noaudio_video, cfg, db, stub_stt):
    with pytest.raises(NoAudioStream):
        run_pipeline(video_path=noaudio_video, cfg=cfg, db=db, provider=MockProvider())
    jobs = JobRepository(db).list_all()
    assert len(jobs) == 1
    assert jobs[0].state == "failed"
    assert jobs[0].error_code == "E_NO_AUDIO"


def test_pipeline_cancel_marks_cancelled(sample_video, cfg, db, stub_stt):
    with pytest.raises(_Cancelled):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db,
                     provider=MockProvider(), cancel=lambda: True)
    jobs = JobRepository(db).list_all()
    assert jobs[-1].state == "cancelled"


def test_pipeline_without_provider_fails_cleanly(sample_video, cfg, db, stub_stt):
    with pytest.raises(AppError) as ei:
        run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=None)
    assert ei.value.code == "E_PROVIDER_CONFIG"
    jobs = JobRepository(db).list_all()
    assert jobs[-1].state == "failed"
    assert jobs[-1].error_code == "E_PROVIDER_CONFIG"


def test_pipeline_progress_callback_reports_stages(sample_video, cfg, db, stub_stt):
    seen: list[str] = []
    run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider(),
                 progress=lambda stage, frac: seen.append(stage))
    for stage in ("probing", "extracting", "transcribing", "summarizing", "rendering"):
        assert stage in seen
    assert seen.index("probing") < seen.index("extracting") < seen.index("transcribing")


def test_pipeline_backfills_provider_for_gui_created_job(sample_video, cfg, db,
                                                         stub_stt):
    """บั๊ก #33 ชั้น 2: job ที่สร้างจากคิว GUI เก่า (provider/model = NULL)
    ต้องได้ provider ที่รันจริงบันทึกกลับตอน pipeline ทำงาน."""
    vid = VideoRepository(db).register(sample_video)
    jrepo = JobRepository(db)
    jid = jrepo.create(vid.video_id).job_id  # แบบเก่า: ไม่มี provider/model
    assert jrepo.get(jid).provider_id is None

    run_pipeline(video_path=sample_video, cfg=cfg, db=db,
                 provider=MockProvider(), job_id=jid)

    job = jrepo.get(jid)
    assert job.provider_id == cfg.provider.provider_id
    assert job.model_id == cfg.provider.model_id
    assert job.state == "completed"


def test_pipeline_end_to_end_audio_only_wav(tmp_path, cfg, db, stub_stt, ffmpeg_paths):
    """ฟีเจอร์ #49: ไฟล์เสียงล้วน .wav (ไม่มี video stream) รัน pipeline จบครบ —
    probe ผ่าน → ffmpeg extract → STT stub → MockProvider → .md + manifest."""
    import subprocess

    ff, _ = ffmpeg_paths
    src = tmp_path / "lecture.wav"
    res = subprocess.run(
        [ff, "-y", "-v", "error", "-f", "lavfi",
         "-i", "sine=frequency=440:duration=6", "-ac", "1", "-ar", "16000", str(src)],
        capture_output=True, text=True, timeout=120, shell=False,
        encoding="utf-8", errors="replace",
    )
    assert res.returncode == 0, res.stderr

    result = run_pipeline(video_path=src, cfg=cfg, db=db, provider=MockProvider())

    assert result.output_md.exists()
    text = result.output_md.read_text(encoding="utf-8")
    assert "lecture.wav" in text  # provenance: source filename ใน frontmatter
    assert f"videomd://open?id={result.video_id}&t=0" in text

    jrepo = JobRepository(db)
    job = jrepo.get(result.job_id)
    assert job.state == "completed"
    assert job.output_path == str(result.output_md)

    rec = VideoRepository(db).get(result.video_id)
    assert rec is not None and rec.duration_seconds and rec.duration_seconds > 0

    manifest = Path(cfg.output_dir) / "video_links.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data[0]["video_id"] == result.video_id
    assert data[0]["relative_path"] == "lecture.wav"
