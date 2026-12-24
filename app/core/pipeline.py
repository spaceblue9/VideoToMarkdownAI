"""Pipeline orchestration: probe -> extract -> transcribe -> summarize -> render -> export.

- synchronous worker function (รันใน QThreadPool worker / CLI)
- progress + cancel ผ่าน callback
- persist transcript/chapters JSON เป็น artifacts (versioned schema)
- ไม่เขียนทับ source MP4 และ output เดิม (atomic write + confirmation flag)
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..core.config import AppConfig
from ..core.errors import AppError, VisionPrivacyError, error_to_row
from ..core.models import ChaptersDoc, Transcript
from ..export import markdown as md
from ..media.ffmpeg import extract_audio, temp_wav_dir
from ..media.probe import probe_video
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from ..storage.video_repository import VideoRepository
from ..summarization.summarizer import Summarizer
from ..transcription.whisper_engine import STTOptions, WhisperEngine

ProgressFn = Callable[[str, float], None]  # (stage, 0..1)
CancelFn = Callable[[], bool]


@dataclass
class PipelineResult:
    job_id: str
    video_id: str
    output_md: Path
    transcript: Transcript
    doc: ChaptersDoc
    warnings: list[str]


def _template_part(template_path: str | Path | None) -> str:
    """Hash of template file content — editing the template must change the fingerprint (T304)."""
    if template_path is None:
        from ..export.template_loader import TEMPLATE_NAME, default_template_dir

        template_path = default_template_dir() / TEMPLATE_NAME
    try:
        data = Path(template_path).read_bytes()
    except OSError:
        return "missing"
    return hashlib.sha256(data).hexdigest()[:16]


def config_fingerprint(cfg: AppConfig, stt_model: str, *,
                       template_path: str | Path | None = None) -> str:
    """Cache key: input config + model + template version (invalidation on change)."""
    if template_path is None and cfg.template_dir:
        from ..export.template_loader import TEMPLATE_NAME

        candidate = Path(cfg.template_dir) / TEMPLATE_NAME
        if candidate.exists():
            template_path = candidate  # user template edit must change fingerprint (T304)
    payload = json.dumps(
        {
            "provider": cfg.provider.provider_id,
            "model": cfg.provider.model_id,
            "stt": stt_model,
            "chunk": cfg.max_chunk_chars,
            "overlap": cfg.chunk_overlap_segments,
            "schema": 1,
            "template": _template_part(template_path),
            "vision": [cfg.vision.enabled, cfg.vision.max_frames_per_video,
                       cfg.vision.frame_interval_s, cfg.vision.embed_base64],
            "length_preset": cfg.summary_length_preset,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def run_pipeline(
    *,
    video_path: str | Path,
    cfg: AppConfig,
    db: Database,
    provider=None,
    output_dir: str | Path | None = None,
    job_id: str | None = None,
    progress: ProgressFn | None = None,
    cancel: CancelFn | None = None,
    overwrite: bool = False,
    title: str | None = None,
) -> PipelineResult:
    from ..licensing import require_active

    require_active()
    video_path = Path(video_path)
    videos = VideoRepository(db)
    jobs = JobRepository(db)

    def set_stage(job, stage: str, frac: float = 0.0):
        if job:
            jobs.set_state(job.job_id, stage, frac)
        if progress:
            progress(stage, frac)

    def check_cancel(job):
        if cancel and cancel():
            if job:
                jobs.set_state(job.job_id, "cancelled")
            raise _Cancelled()

    # --- register video (dedup by fast signature) ---
    existing = videos.find_by_signature(video_path)
    if existing and existing.file_path == str(video_path.resolve()):
        rec = existing
    else:
        rec = videos.register(video_path, title=title)
    video_id = rec.video_id
    job = jobs.get(job_id) if job_id else jobs.create(
        video_id,
        provider_id=cfg.provider.provider_id,
        model_id=cfg.provider.model_id,
        config_fingerprint=config_fingerprint(cfg, cfg.stt_model),
    )
    if job is None:
        job = jobs.create(video_id)
    if job.provider_id is None or job.model_id is None:
        # บั๊ก #33: job ที่สร้างจากคิว GUI เก่าไม่บันทึก provider/model →
        # บันทึก provider ที่รันจริงตอนนี้เป็นหลักฐาน (ข้อมูลเก่าได้แก้ไปด้วย)
        jobs.set_state(job.job_id, job.state,
                       provider_id=cfg.provider.provider_id,
                       model_id=cfg.provider.model_id)
        job = jobs.get(job.job_id)

    tmp_dir: Path | None = None
    try:
        # --- probe ---
        set_stage(job, "probing")
        ff, fp = cfg.resolved_ffmpeg()
        probe = probe_video(fp, video_path)
        videos.update_metadata(video_id, duration_seconds=probe.duration_seconds)
        check_cancel(job)

        # --- extract audio ---
        set_stage(job, "extracting")
        tmp_dir = temp_wav_dir()
        wav = extract_audio(ff, video_path, tmp_dir / "audio.wav")
        check_cancel(job)

        # --- transcribe (local STT) ---
        set_stage(job, "transcribing")
        engine = WhisperEngine(STTOptions(
            model=cfg.stt_model, device=cfg.stt_device, compute_type=cfg.stt_compute_type,
            language=cfg.stt_language, vad=cfg.stt_vad,
        ))

        def stt_progress(frac: float):
            # persist ความคืบหน้าจริงลง DB ด้วย (ไม่ใช่แค่ callback ในหน่วยความจำ) —
            # ผู้ใช้เห็น % บนตาราง Queue ระหว่าง STT ยาว ๆ (feedback 2026-12-14)
            check_cancel(job)
            if job:
                jobs.set_state(job.job_id, "transcribing", frac)
            if progress:
                progress("transcribing", frac)

        transcript = engine.transcribe(
            wav, video_id=video_id, duration_seconds=probe.duration_seconds,
            progress_callback=stt_progress, cancel_check=cancel,
        )
        transcript.validate()
        transcript_path = tmp_dir / "transcript.json"
        transcript_path.write_text(
            json.dumps(transcript.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        jobs.add_artifact(job.job_id, "transcript_json", str(transcript_path))
        check_cancel(job)

        # --- summarize (LLM provider) ---
        set_stage(job, "summarizing")
        if provider is None:
            raise AppError("ยังไม่ได้ตั้งค่า summarization provider", code="E_PROVIDER_CONFIG")
        summarizer = Summarizer(
            provider, max_chunk_chars=cfg.max_chunk_chars, overlap_segments=cfg.chunk_overlap_segments,
            length_preset=cfg.summary_length_preset,
        )
        result = asyncio.run(summarizer.run(transcript))
        check_cancel(job)

        chapters_path = tmp_dir / "chapters.json"
        chapters_path.write_text(
            json.dumps(result.doc.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        jobs.add_artifact(job.job_id, "chapter_json", str(chapters_path))

        # --- visual enrichment (optional; privacy-gated; T402-T405) ---
        # กติกา: vision ปิดเป็นค่าเริ่มต้น; เปิดแล้วต้อง privacy_approved;
        # ความล้มเหลวของ vision (network/model) = best-effort (warn + จบงานต่อ),
        # แต่ VisionPrivacyError = policy violation -> fail job ดัง ๆ
        evidence_by_chapter: dict[int, list] = {}
        unmatched_frames: list = []
        all_warnings = list(result.warnings)
        if cfg.vision.enabled:
            # NOTE: ใช้ state "summarizing" ต่อ (vision = ส่วนขยายของ summarize)
            # เพราะ CHECK constraint ใน SQLite schema ระบุรายการ state ที่รองรับไว้ —
            # เพิ่ม state ใหม่ต้องทำ migration (สร้างตารางใหม่) ซึ่งไม่จำเป็น ณ ตอนนี้
            set_stage(job, "summarizing", 0.85)
            try:
                (evidence_by_chapter, unmatched_frames,
                 vision_warnings, vision_notes) = _run_vision_stage(
                    cfg, provider, video_path, probe.duration_seconds,
                    transcript, result.doc, tmp_dir, cancel,
                )
                all_warnings.extend(vision_warnings)
                vpath = tmp_dir / "vision_notes.json"
                vpath.write_text(
                    json.dumps(
                        [{"t_seconds": n.t_seconds, "image_path": n.image_path,
                          "description": n.description, "contains_code": n.contains_code,
                          "uncertain_spans": n.uncertain_spans, "provider_id": n.provider_id}
                         for n in vision_notes],
                        ensure_ascii=False, indent=1,
                    ),
                    encoding="utf-8",
                )
                jobs.add_artifact(job.job_id, "vision_json", str(vpath))
            except VisionPrivacyError:
                raise  # policy violation — fail the job loudly, no silent skip
            except AppError as e:
                all_warnings.append(f"ข้ามการวิเคราะห์ภาพ (vision): {e.user_message_th}")

        # --- render + export ---
        set_stage(job, "rendering", 0.9)
        out_dir = Path(output_dir or cfg.output_dir or (video_path.parent / "markdown"))
        stem = md.safe_filename(video_path.stem, video_id)
        out_md = out_dir / f"{stem}.md"
        all_evidence = [e for lst in evidence_by_chapter.values() for e in lst] + unmatched_frames
        if all_evidence:
            from ..export.assets import export_frame_assets

            export_frame_assets(all_evidence, out_md, embed_base64=cfg.vision.embed_base64)
        content = md.render(
            transcript, result.doc, video_id=video_id, source_filename=video_path.name,
            provider_id=result.provider_id, model_id=result.model_id,
            warnings=all_warnings, dropped=result.dropped,
            evidence_by_chapter=evidence_by_chapter, unmatched_frames=unmatched_frames,
            user_template_dir=cfg.template_dir or None,
        )
        md.atomic_write_text(out_md, content, overwrite=overwrite)
        md.export_manifest(video_id, video_path, rec.sha256, out_md)
        jobs.add_artifact(job.job_id, "markdown", str(out_md), md.content_checksum(content))
        # A1 (Meetily-style transcript tab): บันทึก transcript เป็น sidecar ข้าง .md
        # เสมอ — artifact ใน temp ถูกลบตอนจบงาน แต่ไฟล์นี้อยู่ถาวรให้หน้า
        # Completed เปิดแท็บ Transcript + คลิก timestamp ข้ามวิดีโอได้
        sidecar = out_dir / f"{stem}.transcript.json"
        sidecar.write_text(
            json.dumps(transcript.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        jobs.add_artifact(job.job_id, "transcript_sidecar", str(sidecar))
        jobs.mark_completed(job.job_id, str(out_md))

        return PipelineResult(
            job_id=job.job_id, video_id=video_id, output_md=out_md,
            transcript=transcript, doc=result.doc, warnings=result.warnings,
        )
    except _Cancelled:
        raise
    except AppError as e:
        if job:
            code, msg = error_to_row(e)
            jobs.mark_failed(job.job_id, code, msg)
        raise
    except Exception as e:
        if job:
            code, msg = error_to_row(e)
            jobs.mark_failed(job.job_id, code, msg)
        raise AppError(str(e)) from e
    finally:
        if tmp_dir is not None:
            # keep artifacts? cleanup temp audio but preserve JSON artifacts per config
            import shutil

            shutil.rmtree(tmp_dir, ignore_errors=True)


class _Cancelled(Exception):
    pass


def _run_vision_stage(cfg: AppConfig, provider, video_path: Path, duration_s: float,
                      transcript: Transcript, doc: ChaptersDoc, tmp_dir: Path,
                      cancel: CancelFn | None):
    """T402-T404: extract frames -> analyze (privacy-gated) -> merge with chapters.

    Returns (evidence_by_chapter, unmatched_frames, warnings, vision_notes).
    Raises VisionPrivacyError (policy) or AppError (transient/config) — caller decides.
    """
    from ..media.frames import extract_representative_frames
    from ..summarization.vision import VisionAnalyzer
    from ..summarization.vision_merge import merge_visual_evidence

    cfg.vision.validate_for_use()
    analyzer = VisionAnalyzer(provider, cfg.vision)  # privacy gate inside __init__
    ff, _ = cfg.resolved_ffmpeg()
    refs = extract_representative_frames(
        ff, video_path, duration_s, tmp_dir / "frames",
        sample_interval_s=cfg.vision.frame_interval_s,
        max_frames=cfg.vision.max_candidate_frames,
    )
    # thin to the final per-video cap, evenly across the recording
    n = cfg.vision.max_frames_per_video
    if len(refs) > n:
        step = len(refs) / n
        refs = [refs[min(len(refs) - 1, int(i * step))] for i in range(n)]
    if not refs:
        return {}, [], ["ไม่พบเฟรมตัวแทนในวิดีโอนี้ — ข้ามการวิเคราะห์ภาพ"], []

    async def analyze_all():
        notes = []
        for r in refs:
            if cancel and cancel():
                raise _Cancelled()
            notes.append(await analyzer.analyze_frame(r))
        return notes

    notes = asyncio.run(analyze_all())
    merged = merge_visual_evidence(transcript, doc.chapters, notes)
    return merged.evidence_by_chapter, merged.unmatched, merged.review_warnings, notes
