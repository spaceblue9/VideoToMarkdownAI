"""Queue worker — รัน pipeline ใน background thread (QRunnable), UI ไม่ค้าง.

Concurrency bound: worker เดียว (CPU int8 STT + API calls); ขยายเป็น pool ได้ภายหลัง
"""
from __future__ import annotations

import logging
import threading

from PySide6 import QtCore

from ..core.config import AppConfig
from ..core.errors import AppError, error_to_row
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from .pipeline import run_pipeline

log = logging.getLogger(__name__)

RUNNABLE_STATES = ("probing", "extracting", "transcribing", "summarizing", "rendering")


class QueueWorker(QtCore.QRunnable):
    """Processes queued/paused jobs sequentially; cancel/pause checked between stages."""

    def __init__(self, cfg: AppConfig, db: Database, overwrite_job_ids: set | None = None):
        super().__init__()
        self.cfg = cfg
        self.db = db
        self._cancel = False
        # A2 (Re-run): job ที่ผู้ใช้กด "รันซ้ำ" — output เดิมจะถูกเขียนทับ
        # (มี dialog ยืนยัน AC-18 แล้วที่หน้า Queue ก่อนถึงที่นี่)
        self._overwrite_job_ids = overwrite_job_ids if overwrite_job_ids is not None else set()
        # บั๊ก #27: PySide6 6.12 — Signal ที่ประกาศบน QRunnable (ทั้ง class-level
        # และ instance-level) ไม่ถูก bind (ไม่มี .connect/.emit; emit/attr access
        # ทำให้ process crash ทันที) — ใช้ threading.Event + callback object แทน
        self.finished_all = _FinishedCallback()
        self._finished_event = threading.Event()

    def cancel(self):
        self._cancel = True

    def run(self):  # noqa: D102 — QRunnable entry
        from ..licensing import LicenseError, require_active

        try:
            require_active()
        except LicenseError:
            self._finished_event.set()
            self.finished_all.call()
            return
        jobs = JobRepository(self.db)
        jobs.recover_interrupted()
        provider = None
        try:
            from ..providers.manager import create_provider

            if self.cfg.provider.provider_id != "mock":
                provider = create_provider(self.cfg.provider)
        except AppError as e:
            log.error("provider init failed: %s", e)

        while not self._cancel:
            try:
                require_active()
            except LicenseError:
                break
            pending = jobs.list_by_state("queued", "paused")
            if not pending:
                break
            job = pending[0]
            # mock provider ใช้ใน test เท่านั้น — ไม่ผ่าน manager registry
            if self.cfg.provider.provider_id == "mock":
                from ..providers.mock import MockProvider

                provider = MockProvider()
            try:
                self._run_job(jobs, job, provider)
            except LicenseError:
                break
            except AppError as e:
                code, msg = error_to_row(e)
                log.error("job %s failed: %s", job.job_id, msg)
            except Exception as e:  # defensive: never kill the worker loop
                code, msg = error_to_row(e)
                log.exception("job %s crashed", job.job_id)
                jobs.mark_failed(job.job_id, code, msg)
        self._finished_event.set()
        self.finished_all.call()

    def wait_finished(self, timeout: float | None = None) -> bool:
        """Block until run() finishes (or timeout). ใช้ใน test/CLI ที่ต้องรู้เมื่อเสร็จ."""
        return self._finished_event.wait(timeout)

    def _run_job(self, jobs: JobRepository, job, provider):
        from ..storage.video_repository import VideoRepository

        video = VideoRepository(self.db).get(job.video_id)
        if video is None:
            jobs.mark_failed(job.job_id, "E_VIDEO_NOT_FOUND", "ไม่พบบันทึกวิดีโอ")
            return
        try:
            run_pipeline(
                video_path=video.file_path,
                cfg=self.cfg,
                db=self.db,
                provider=provider,
                job_id=job.job_id,
                cancel=lambda: self._cancel,
                overwrite=job.job_id in self._overwrite_job_ids,
            )
        except Exception:
            if self._cancel:
                jobs.set_state(job.job_id, "cancelled")
            else:
                raise


class _FinishedCallback:
    """Callback object แทน Signal ของ Qt — see bug #27 ใน __init__ ของ QueueWorker.

    PySide6 6.12 ทำให้ Signal บน QRunnable ใช้ไม่ได้ (bind ไม่ครบ + crash เมื่อ
    เข้าถึง attribute) — callback ธรรมดาปลอดภัยและ test ได้ง่ายกว่า.
    """

    def __init__(self):
        self._callbacks: list = []

    def connect(self, fn) -> None:
        self._callbacks.append(fn)

    def call(self) -> None:
        for fn in list(self._callbacks):
            fn()

