"""บั๊ก #31 — worker จบแล้ว refresh ต้องวิ่งบน GUI thread เท่านั้น.

incident 2026-12-14 (exe ที่ผู้ใช้กดจริง): `QueueWorker.run()` เรียก callback จบงาน
ตรง ๆ จาก worker thread → `refresh()` สร้าง/แก้ widget ข้าม thread → Qt internal
lock deadlock → ทั้งโปรเซส Not Responding, CPU 0, DB ไม่ขยับ (ผู้ใช้เห็นนาฬิกาทรายค้าง)

แก้: ต่อ callback ผ่าน `_RefreshBridge` (QObject + Signal) — emit จาก thread ไหน
ก็ได้ Qt จะ queue การเรียก receiver ไปที่ thread ของ receiver (GUI) อัตโนมัติ
"""
from __future__ import annotations

import threading
import time

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtCore  # noqa: E402

from app.core.config import AppConfig, ProviderConfig  # noqa: E402
from app.storage.db import Database  # noqa: E402


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_worker_completion_refresh_runs_on_gui_thread(qapp, tmp_path, monkeypatch):
    """callback จบงานถูกยิงจาก pool (worker) thread → refresh ต้องถูก marshal กลับ GUI thread.

    หมายเหตุ: ไม่เรียก `worker.run()` เอง because `_start_pending()` schedule worker
    เข้า global QThreadPool อยู่แล้ว — เรียกซ้ำ = run สองรอบ + race กับ teardown
    (pool thread อาจรันหลัง page ถูกปิด → emit บน bridge ที่ถูก delete)
    """
    from app.ui import queue_view

    db = Database(tmp_path / "q31.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="m"))

    idents: list[int] = []
    orig_refresh = queue_view.QueuePage.refresh

    def spy(self):  # บันทึก thread ที่ refresh จริง ๆ วิ่ง
        idents.append(threading.get_ident())
        orig_refresh(self)

    monkeypatch.setattr(queue_view.QueuePage, "refresh", spy)
    page = queue_view.QueuePage(cfg)
    pool = QtCore.QThreadPool.globalInstance()
    try:
        page._start_pending()  # สร้าง worker + ต่อ bridge + schedule เข้า pool
        worker = page._worker
        # pool thread (ไม่ใช่ GUI thread) ต้องรัน run() จบภายในเวลาสมเหตุสมผล
        assert pool.waitForDone(10000), "pool ไม่จบภายใน 10s"
        # queued signal ต้องถูก process บน GUI thread
        deadline = time.time() + 5
        while not idents and time.time() < deadline:
            qapp.processEvents()
            time.sleep(0.02)
        assert idents, "refresh ไม่ถูกเรียกหลัง worker จบ"
        # ทุกครั้งที่บันทึกต้องเป็น thread เดียวกับ GUI (main thread ของเทสต์)
        gui_ident = threading.get_ident()
        assert idents[-1] == gui_ident, (
            f"refresh วิ่งบน thread ของ worker ({idents[-1]}) ไม่ใช่ GUI ({gui_ident}) — "
            "bug #31 comeback: callback ข้าม thread จะ deadlock Qt")
        assert worker.wait_finished(0)
    finally:
        pool.waitForDone(10000)  # กัน late emit หลัง page ปิด
        page._timer.stop()
        page.close()
