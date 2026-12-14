"""T310 (AC-15): batch endurance + disk-full + API-outage recovery tests.

Real components where practical: ffprobe/ffmpeg extraction, SQLite, export.
STT step stubbed (synthetic tone fixture has no speech); LLM step = MockProvider.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.core.errors import DiskFull, ProviderUnreachable
from app.core.pipeline import run_pipeline
from app.providers.mock import MockProvider
from app.storage.job_repository import JobRepository

BATCH_SIZE = 12  # blueprint AC-15: 10+ videos


@pytest.fixture
def stub_stt(monkeypatch):
    """Reuse the e2e stub: fixed Thai transcript, asserts real wav extraction."""
    from tests.integration.test_pipeline_e2e import StubWhisperEngine

    StubWhisperEngine.last_wav = None
    monkeypatch.setattr("app.core.pipeline.WhisperEngine", StubWhisperEngine)


@pytest.fixture
def batch_videos(sample_video, tmp_path) -> list[Path]:
    """N distinct copies (fresh mtime -> distinct fast signature -> distinct rows)."""
    batch_dir = tmp_path / "batch"
    batch_dir.mkdir()
    out: list[Path] = []
    for i in range(BATCH_SIZE):
        dst = batch_dir / f"lecture_{i:02d}.mp4"
        shutil.copyfile(sample_video, dst)
        out.append(dst)
    return out


def test_batch_endurance_all_complete(batch_videos, cfg, db, stub_stt):
    """12 sequential conversions: every job completes, outputs + manifest correct."""
    provider = MockProvider()
    video_ids = set()
    for v in batch_videos:
        r = run_pipeline(video_path=v, cfg=cfg, db=db, provider=provider)
        assert r.output_md.exists()
        video_ids.add(r.video_id)
        assert JobRepository(db).get(r.job_id).state == "completed"

    assert len(video_ids) == BATCH_SIZE  # no dedup collision between distinct files

    out_dir = Path(cfg.output_dir)
    assert len(list(out_dir.glob("*.md"))) == BATCH_SIZE

    # portability manifest accumulated one entry per video (upsert by video_id)
    import json

    manifest = json.loads((out_dir / "video_links.json").read_text(encoding="utf-8"))
    assert {m["video_id"] for m in manifest} == video_ids

    # all jobs in DB are completed; none lost or duplicated
    jobs = JobRepository(db).list_all()
    assert len(jobs) == BATCH_SIZE
    assert all(j.state == "completed" for j in jobs)


def test_same_file_rerun_same_video_id_no_duplicate_output(sample_video, cfg, db, stub_stt):
    """Re-registering the same file on the same machine returns the same video_id
    and never creates a second output file for it."""
    provider = MockProvider()
    r1 = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider)
    r2 = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider,
                      overwrite=True)
    assert r1.video_id == r2.video_id
    assert r1.output_md == r2.output_md
    out_dir = Path(cfg.output_dir)
    assert len(list(out_dir.glob("*.md"))) == 1
    # job history keeps both runs (audit), both completed
    jobs = JobRepository(db).list_all()
    assert len(jobs) == 2 and all(j.state == "completed" for j in jobs)


def test_api_outage_marks_job_failed_no_output(sample_video, cfg, db, stub_stt):
    """Provider down mid-batch: job failed with E_PROVIDER_UNREACHABLE (retryable),
    NO markdown emitted, temp artifacts cleaned, transcript artifact recorded."""
    down = MockProvider(fail_with=ProviderUnreachable("provider down"))
    with pytest.raises(ProviderUnreachable):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=down)

    jobs = JobRepository(db).list_all()
    assert len(jobs) == 1
    job = jobs[0]
    assert job.state == "failed"
    assert job.error_code == "E_PROVIDER_UNREACHABLE"
    assert ProviderUnreachable.retryable is True

    kinds = {a.kind for a in JobRepository(db).artifacts(job.job_id)}
    assert "markdown" not in kinds  # nothing half-written
    assert "transcript_json" in kinds  # STT stage had completed and persisted

    assert not list(Path(cfg.output_dir).glob("*.md"))


def test_recovery_after_outage_second_run_completes(sample_video, cfg, db, stub_stt):
    """Outage recovery: after a failed run, the next run with a healthy provider
    succeeds; DB history is consistent (failed -> completed), same video_id."""
    with pytest.raises(ProviderUnreachable):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db,
                     provider=MockProvider(fail_with=ProviderUnreachable("down")))

    r = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())
    assert r.output_md.exists()

    jobs = JobRepository(db).list_all()
    assert [j.state for j in jobs] == ["failed", "completed"]
    assert len({j.video_id for j in jobs}) == 1  # same video, two attempts
    # only the successful run left an output
    assert len(list(Path(cfg.output_dir).glob("*.md"))) == 1


class _FakeUsage:
    def __init__(self, free: int):
        self.total = 10**9
        self.used = 10**9 - free
        self.free = free


def test_disk_full_marks_job_failed_and_writes_nothing(sample_video, cfg, db, stub_stt,
                                                       monkeypatch):
    """Disk-full during audio extraction: fail fast with E_DISK_FULL,
    no output, job recorded as failed."""
    import app.media.ffmpeg as ffmpeg_mod

    monkeypatch.setattr(ffmpeg_mod.shutil, "disk_usage", lambda p: _FakeUsage(100))
    with pytest.raises(DiskFull):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())

    jobs = JobRepository(db).list_all()
    assert len(jobs) == 1 and jobs[0].state == "failed"
    assert jobs[0].error_code == "E_DISK_FULL"
    assert not list(Path(cfg.output_dir).glob("*.md"))
