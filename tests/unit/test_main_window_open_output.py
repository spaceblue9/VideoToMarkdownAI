"""MainWindow — เปิด output ต้องสลับไปหน้า Preview ด้วย (regression bug #28).

manual check 2026-12-14 (T114): ผู้ใช้กด "เปิด output" แล้ว "ไม่มีอะไรเกิดขึ้น" —
จริง ๆ ไฟล์ถูกโหลดเข้า PreviewPage (stack index ของ "Completed") แต่ nav ไม่
สลับหน้า → ผู้ใช้ยืนอยู่หน้า Queue จึงไม่เห็นอะไรเลย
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


@pytest.fixture(autouse=True)
def _no_keyring(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")


def test_open_output_button_switches_nav_to_preview(qapp, tmp_path, monkeypatch):
    """กดปุ่ม "เปิด output" ที่หน้า Queue → ต้องโหลดไฟล์ + สลับ nav ไปหน้า preview."""
    from app.ui import queue_view
    from app.ui.main_window import MainWindow

    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="m"))
    db = Database(tmp_path / "t.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)

    out_md = tmp_path / "result.md"
    out_md.write_text("# บททดสอบ T114\n", encoding="utf-8")
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"x" * 512)
    vid = VideoRepository(db).register(clip)
    job = JobRepository(db).create(vid.video_id, provider_id="mock", model_id="m")
    JobRepository(db).mark_completed(job.job_id, str(out_md))

    w = MainWindow(cfg)
    try:
        w.nav.setCurrentRow(1)  # จำลองผู้ใช้ยืนอยู่หน้า Queue
        w.queue_page.refresh()
        assert w.nav.currentRow() == 1
        w.queue_page.table.setCurrentCell(0, 0)
        w.queue_page.btn_open.click()  # กดปุ่ม "เปิด output" จริง
        preview_index = w.stack.indexOf(w.preview_page)
        # เดิม (#28): nav stays at 1 → "ไม่มีอะไรเกิดขึ้น"
        assert w.nav.currentRow() == preview_index
        assert w.stack.currentWidget() is w.preview_page
        assert w.preview_page.current_path == out_md
        assert "บททดสอบ T114" in w.preview_page.editor.toPlainText()
    finally:
        w.close()
