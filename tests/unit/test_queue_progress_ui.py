"""Queue page — progress bar + status line + button gating (feedback ผู้ใช้ 2026-12-14).

คำขอผู้ใช้: "เวลาทำงานไม่รู้เลยว่าทำงานอยู่หรือ Error ไม่มี progress bar บอกหรือ
Percent เลย และปุ่มกดยัง Active อยู่ กดซ้ำได้อีก"
→ คอลัมน์ Progress ต้องเป็น progress bar จริง, แถว running ต้อง tint, status line
ต้องบอกงาน+stage+% ที่รันอยู่, และ Start/Retry ต้องปิดระหว่างมี worker รัน,
ปุ่มเปิด output/วิดีโอ/ยกเลิกต้องเลือกแถวก่อนจึงใช้ได้
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtCore  # noqa: E402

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


class _FakeWorker:
    """wait_finished(0) -> True หมายถึงจบแล้ว — จำลอง running/finished worker."""

    def __init__(self, running: bool):
        self._running = running

    def wait_finished(self, timeout=None) -> bool:
        return not self._running


def _make_page(tmp_path, monkeypatch):
    from app.ui import queue_view

    db = Database(tmp_path / "q.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="m"))
    page = queue_view.QueuePage(cfg)
    return page, db


def test_progress_bar_status_line_and_button_gating(qapp, tmp_path, monkeypatch):
    page, db = _make_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "c.mp4"
        clip.write_bytes(b"x" * 512)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        jid = jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id
        jrepo.set_state(jid, "transcribing", 0.42)
        page.refresh()

        # --- progress bar จริงในคอลัมน์ Progress (คอลัมน์ 3) ---
        bar = page.table.cellWidget(0, 3)
        assert bar is not None
        assert bar.value() == 42
        assert bar.format().startswith("42%")
        # --- status line บอกงานที่รัน ---
        assert "กำลังทำงาน" in page.status_line.text()
        assert "42%" in page.status_line.text()
        # --- แถว running ต้อง tint พื้น (SolidPattern + สี lavender) ---
        bg = page.table.item(0, 0).background()
        assert bg.style() == QtCore.Qt.BrushStyle.SolidPattern
        assert bg.color().name() == "#efe9f8"

        # --- ยังไม่มี worker → Start เปิด ---
        assert page.btn_start.isEnabled()
        # --- จำลอง worker กำลังรัน → Start/Retry ปิด ---
        page._active_workers = [_FakeWorker(running=True)]
        page.refresh()
        assert not page.btn_start.isEnabled()
        assert not page.btn_retry.isEnabled()
        # --- ยังไม่เลือกแถว → ปุ่มเปิด/ยกเลิก ปิด ---
        page.table.clearSelection()
        page._update_buttons()
        assert not page.btn_open.isEnabled()
        assert not page.btn_open_video.isEnabled()
        assert not page.btn_cancel.isEnabled()
        # --- เลือกแถว → เปิดใช้ ---
        page.table.setCurrentCell(0, 0)
        assert page.btn_open.isEnabled()
        assert page.btn_open_video.isEnabled()
        # --- worker จบ → Start เปิดกลับ ---
        page._active_workers = [_FakeWorker(running=False)]
        page.refresh()
        assert page.btn_start.isEnabled()
    finally:
        page._timer.stop()
        page.close()


def test_completed_job_not_tinted_and_default_hint(qapp, tmp_path, monkeypatch):
    """งานเสร็จแล้วต้องไม่ tint + status line กลับเป็น default."""
    page, db = _make_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "c2.mp4"
        clip.write_bytes(b"x" * 512)
        vid = VideoRepository(db).register(clip)
        out = tmp_path / "o.md"
        out.write_text("# x\n", encoding="utf-8")
        jrepo = JobRepository(db)
        jrepo.mark_completed(jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id,
                             str(out))
        page.refresh()
        # item default = NoBrush (ไม่มี tint) — completed ต้องไม่ถูก tint
        assert page.table.item(0, 0).background().style() == QtCore.Qt.BrushStyle.NoBrush
        from app.ui.queue_view import _DEFAULT_HINT
        assert page.status_line.text() == _DEFAULT_HINT
    finally:
        page._timer.stop()
        page.close()
