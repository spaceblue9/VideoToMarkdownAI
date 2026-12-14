"""T402-T405 pipeline integration: vision stage end-to-end with mock provider.

Real components: ffmpeg frame extraction, dedup, JPEG export, merge, asset export,
markdown render. STT stubbed (fixture = synthetic tone); LLM = MockProvider.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.core.config import VisionConfig
from app.core.errors import VisionPrivacyError
from app.core.pipeline import run_pipeline
from app.providers.mock import MockProvider
from app.storage.job_repository import JobRepository
from tests.integration.test_pipeline_e2e import StubWhisperEngine


@pytest.fixture
def stub_stt(monkeypatch):
    monkeypatch.setattr("app.core.pipeline.WhisperEngine", StubWhisperEngine)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def vision_cfg(**kw) -> VisionConfig:
    base = dict(enabled=True, privacy_approved=True, max_frames_per_video=3,
                frame_interval_s=1.0, max_candidate_frames=10)
    base.update(kw)
    return VisionConfig(**base)


def test_pipeline_vision_enabled_produces_evidence(sample_video, cfg, db, stub_stt, tmp_path):
    src_hash = sha256(sample_video)
    cfg.vision = vision_cfg()

    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())

    text = result.output_md.read_text(encoding="utf-8")
    # evidence section rendered with relative image refs
    assert "ภาพจากวิดีโอ (evidence)" in text or "![เฟรมเวลา" in text
    assert "![เฟรมเวลา" in text
    frames_dir = result.output_md.parent / f"{result.output_md.stem}_frames"
    jpgs = sorted(frames_dir.glob("frame_*.jpg"))
    assert 1 <= len(jpgs) <= 3
    # every referenced image actually exists next to the .md (relative, no absolute paths)
    import re

    refs = re.findall(r"!\[เฟรมเวลา[^\]]*\]\(([^)]+)\)", text)
    assert refs, "no image refs found in markdown"
    for ref in refs:
        assert not ref.startswith(("/", "\\")) and ":" not in ref[:3]
        assert (result.output_md.parent / ref).exists()
    # vision notes persisted as artifact
    jobs = JobRepository(db)
    kinds = [a.kind for a in jobs.artifacts(result.job_id)]
    assert "vision_json" in kinds
    # source video untouched
    assert sha256(sample_video) == src_hash


def test_pipeline_vision_review_warnings_present(sample_video, cfg, db, stub_stt):
    """Mock VISION_JSON returns uncertain_spans -> review warnings must surface."""
    cfg.vision = vision_cfg()
    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())
    text = result.output_md.read_text(encoding="utf-8")
    assert "[ต้องตรวจสอบจากวิดีโอ]" in text
    assert "ข้อควรระวังจากการประมวลผล" in text  # warnings section carries vision warnings


def test_pipeline_vision_unapproved_fails_loudly(sample_video, cfg, db, stub_stt):
    cfg.vision = vision_cfg(privacy_approved=False)
    with pytest.raises(VisionPrivacyError):
        run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())
    # job recorded as failed with the privacy error code
    jobs = JobRepository(db)
    failed = [j for j in jobs.list_by_state("failed")]
    assert failed and failed[-1].error_code == "E_VISION_PRIVACY"


def test_pipeline_vision_provider_failure_is_best_effort(sample_video, cfg, db, stub_stt):
    """Vision model down -> job still completes with transcript summary + warning."""

    class VisionDown(MockProvider):
        async def generate(self, model, messages, *, temperature=0.2):
            user = messages[-1]["content"]
            if isinstance(user, list):
                user = " ".join(p.get("text", "") for p in user
                                if isinstance(p, dict) and p.get("type") == "text")
            if "VISION_JSON" in user:
                from app.core.errors import ProviderUnreachable

                raise ProviderUnreachable("vision model down")
            return await super().generate(model, messages, temperature=temperature)

    cfg.vision = vision_cfg()
    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=VisionDown())
    assert result.output_md.exists()
    text = result.output_md.read_text(encoding="utf-8")
    assert "ข้ามการวิเคราะห์ภาพ" in text
    assert "![เฟรมเวลา" not in text  # no evidence without successful analysis
    # chapters still rendered
    assert "videomd://open?id=" in text


def test_pipeline_vision_disabled_no_egress_no_frames(sample_video, cfg, db, stub_stt):
    """Default: vision off -> zero frames, zero vision calls, no extra folder."""
    provider = MockProvider()
    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=provider)
    text = result.output_md.read_text(encoding="utf-8")
    assert "![เฟรมเวลา" not in text
    frames_dir = result.output_md.parent / f"{result.output_md.stem}_frames"
    assert not frames_dir.exists()
    # no vision calls reached the provider
    assert not any("VISION_JSON" in str(c) for c in provider.calls)
    jobs = JobRepository(db)
    kinds = [a.kind for a in jobs.artifacts(result.job_id)]
    assert "vision_json" not in kinds


def test_pipeline_vision_embed_base64_mode(sample_video, cfg, db, stub_stt):
    cfg.vision = vision_cfg(embed_base64=True)
    result = run_pipeline(video_path=sample_video, cfg=cfg, db=db, provider=MockProvider())
    text = result.output_md.read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in text
    frames_dir = result.output_md.parent / f"{result.output_md.stem}_frames"
    assert not frames_dir.exists()  # single-file mode: no asset folder
