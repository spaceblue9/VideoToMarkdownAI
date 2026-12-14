"""Queue worker + Start button — regression for bug #27.

manual check 2026-12-14: ผู้ใช้กด "เริ่มงานที่รอ" แล้ว crash
"'QueueWorker' object has no attribute 'start'" — PySide6 6.12 ตัด inherited
`QThread.start()`/`isRunning()` จาก `QRunnable` instance. QRunnable ถูก schedule
ผ่าน `QThreadPool.start(runnable)` เท่านั้น.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from app.core.config import AppConfig, ProviderConfig  # noqa: E402
from app.storage.db import Database  # noqa: E402
from app.storage.job_repository import JobRepository  # noqa: E402
from app.storage.video_repository import VideoRepository  # noqa: E402


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_qrunnable_has_no_start_on_pyside6():
    """พิสูจน์ต้นเหตุ: QRunnable instance ไม่มี .start/.isRunning ใน PySide6
    (inherited QThread member ถูกเอาออก) — ทางที่ถูกคือ QThreadPool.start()."""
    from PySide6 import QtCore

    class _R(QtCore.QRunnable):
        def run(self):
            pass

    w = _R()
    assert not hasattr(w, "start")
    assert not hasattr(w, "isRunning")
    assert hasattr(QtCore.QThreadPool.globalInstance(), "start")


def _sample_tone_path():
    from pathlib import Path

    return Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample_tone_6s.mp4"


def test_start_pending_schedules_worker_and_completes_job(qapp, tmp_path, monkeypatch):
    """บั๊ก #27 โดยตรง: กด Start ต้องไม่ AttributeError — worker ถูกส่งเข้า
    QThreadPool และรัน pipeline ครบ -> job completed (mock provider + stub STT)."""
    from PySide6 import QtCore

    from app.ui import queue_view
    from tests.integration.test_pipeline_e2e import StubWhisperEngine

    StubWhisperEngine.last_wav = None
    monkeypatch.setattr("app.core.pipeline.WhisperEngine", StubWhisperEngine)

    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="mock-model"))
    db = Database(tmp_path / "test.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    # fixture จริง (tone 6s, h264 + audio) — ffprobe ต้องผ่าน
    import shutil

    clip = tmp_path / "clip.mp4"
    shutil.copyfile(_sample_tone_path(), clip)
    vid = VideoRepository(db).register(clip)
    job = JobRepository(db).create(vid.video_id, provider_id="mock",
                                   model_id="mock-model")

    page = queue_view.QueuePage(cfg)
    try:
        scheduled = []
        real_start = QtCore.QThreadPool.start

        def fake_start(self, runnable):
            scheduled.append(runnable)
            return real_start(self, runnable)

        monkeypatch.setattr(QtCore.QThreadPool, "start", fake_start)
        # mock ไม่อยู่ใน manager registry — worker สร้าง MockProvider เองเมื่อ cfg เป็น mock
        page._start_pending()  # เดิม: AttributeError 'QueueWorker' object has no attribute 'start'
        assert scheduled and scheduled[0] is page._worker
        QtCore.QThreadPool.globalInstance().waitForDone(60000)
        qapp.processEvents()
        assert JobRepository(db).get(job.job_id).state == "completed"
    finally:
        page.close()
