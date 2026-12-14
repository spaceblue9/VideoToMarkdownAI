"""บั๊ก #33 — คอลัมน์ Provider/Model ในตาราง Queue แสดงแค่ "/" สำหรับงานจากคิว GUI.

incident 2026-12-14 (ผู้ใช้): "ทำไมช่องที่ 5 จึงมีแค่ /" — งาน 2 ตัวล่าสุด
(4248a58e, 4163b60a) เป็น NULL ทั้งคู่ ขณะที่งานเก่า (สร้างผ่าน pipeline ตรง)
มี openwebui/model ครบ

ต้นเหตุ: `ImportPage._enqueue()` เรียก `jobs.create(vid)` เฉย ๆ ไม่ส่ง
provider_id/model_id (ทั้งที่หน้ามี cfg อยู่) + pipeline ใช้ job ที่มีอยู่แล้ว
โดยไม่ backfill → NULL ค้างตลอด → UI render `f"{None or ''}/{None or ''}"` = "/"

แก้ 3 ชั้น:
1. `import_dialog.py` — create พร้อม provider/model จาก cfg
2. `pipeline.py` — job เดิมที่ไม่มี provider/model → บันทึก provider ที่รันจริง
3. `queue_view.py` — ค่าว่างแสดง "ไม่ระบุ" ไม่ใช่ "/"

เทสต์นี้พิสูจน์ชั้น 1 + 3 (service/repo ระดับ unit — pipeline backfill proof
อยู่ใน tests/integration/test_pipeline_e2e.py::test_pipeline_backfills_provider_*)
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtWidgets  # noqa: E402

from app.core.config import AppConfig, ProviderConfig  # noqa: E402
from app.storage.db import Database  # noqa: E402
from app.storage.job_repository import JobRepository  # noqa: E402
from app.storage.video_repository import VideoRepository  # noqa: E402


@pytest.fixture
def qapp():
    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_import_enqueue_records_provider(qapp, tmp_path, monkeypatch):
    """ชั้น 1: เพิ่มงานจากหน้า Import ต้องบันทึก provider/model ของ cfg."""
    from app.ui import import_dialog

    db = Database(tmp_path / "imp.db")
    monkeypatch.setattr(import_dialog, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="openwebui", model_id="m1"))
    page = import_dialog.ImportPage(cfg)
    try:
        clip = tmp_path / "v.mp4"
        clip.write_bytes(b"x" * 512)
        page.pending = [clip]
        monkeypatch.setattr(QtWidgets.QMessageBox, "information",
                            staticmethod(lambda *a, **k: None))
        page._enqueue()
        rows = JobRepository(db).list_all()
        assert len(rows) == 1
        assert rows[0].provider_id == "openwebui"
        assert rows[0].model_id == "m1"
    finally:
        page.close()


def test_queue_provider_column_shows_not_specified(qapp, tmp_path, monkeypatch):
    """ชั้น 3: job NULL → 'ไม่ระบุ' (ไม่ใช่ '/'); job มีค่า → 'provider/model'."""
    from app.ui import queue_view

    db = Database(tmp_path / "q.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="openwebui", model_id="m1"))
    page = queue_view.QueuePage(cfg)
    try:
        clip_old = tmp_path / "old.mp4"
        clip_old.write_bytes(b"x" * 512)
        vid_old = VideoRepository(db).register(clip_old)
        jid_null = JobRepository(db).create(vid_old.video_id).job_id  # แบบเก่า — NULL

        clip_new = tmp_path / "new.mp4"
        clip_new.write_bytes(b"x" * 512)
        vid_new = VideoRepository(db).register(clip_new)
        jid_full = JobRepository(db).create(vid_new.video_id,
                                            provider_id="openwebui", model_id="m1").job_id
        page.refresh()

        # map จาก job id (ท้ายแถว) → ข้อความคอลัมน์ 5 — ไม่พึ่งลำดับแถว
        col5 = {page.table.item(r, 0).text(): page.table.item(r, 4).text()
                for r in range(page.table.rowCount())}
        assert col5[jid_null[-8:]] == "ไม่ระบุ"
        assert col5[jid_full[-8:]] == "openwebui/m1"
        assert "/" not in col5[jid_null[-8:]]
    finally:
        page._timer.stop()
        page.close()
