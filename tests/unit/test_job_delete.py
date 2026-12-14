"""ลบงาน (job) + ไฟล์ที่เกี่ยวข้อง — ความต้องการผู้ใช้ 2026-12-14.

คำขอ: "ในหน้า Queue ไม่มีปุ่มในการลบ Queue งานครับ และเวลาลบ Queue งานให้ลบ
ไฟล์ที่เกี่ยวข้องด้วยครับ" → service layer `app/storage/job_delete.py` +
ปุ่ม "ลบงานที่เลือก" พร้อม confirm dialog (AC-18 pattern: เห็นแผนก่อนตัดสินใจ)

กฎที่ต้องพิสูจน์ในเทสต์นี้:
- ลบไฟล์จริงทุกชนิด: output .md, <stem>_frames/, temp dir videomd_audio_*
- ลบ DB row ตาม FK: artifacts → jobs → videos (video row เหลือเมื่อมี job อื่นอ้าง)
- วิดีโอต้นฉบับไม่ถูกลบเด็ดขาด (แม้มี artifact ชี้ไปที่ต้นฉบับ)
- งานกำลังรัน (RUN_STATES) ลบไม่ได้ + job ไม่พบ → AppError E_JOB_DELETE
- ไฟล์ถูกล็อก (unlink ล้ม) → abort ทั้งก้อน, DB ไม่ถูกแตะ
- UI: ปุ่มปิดจนกว่าจะเลือกแถว + confirm No = ไม่ลบ / Yes = ลบจริง
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.errors import AppError
from app.storage.db import Database
from app.storage.job_delete import delete_job_with_files, plan_job_delete
from app.storage.job_repository import JobRepository
from app.storage.video_repository import VideoRepository


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.db")
    yield d
    d.close()


def _make_completed_job(db, tmp_path, *, name="o.md"):
    """งาน completed ที่มี output .md จริง + วิดีโอต้นฉบับ — คืน (jid, video_id, out_path, clip)."""
    clip = tmp_path / "src.mp4"
    clip.write_bytes(b"x" * 512)
    vid = VideoRepository(db).register(clip)
    jrepo = JobRepository(db)
    jid = jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id
    out = tmp_path / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# x\n", encoding="utf-8")
    jrepo.mark_completed(jid, str(out))
    return jid, vid.video_id, out, clip


def test_plan_collects_output_frames_and_temp_dir(db, tmp_path):
    jid, vid_id, out, clip = _make_completed_job(db, tmp_path)
    frames = out.parent / f"{out.stem}_frames"
    frames.mkdir()
    (frames / "f1.jpg").write_bytes(b"jpg")
    tdir = tmp_path / "videomd_audio_fake"
    tdir.mkdir()
    wav = tdir / "audio.wav"
    wav.write_bytes(b"wav")
    stray = tmp_path / "extra.json"
    stray.write_text("{}", encoding="utf-8")
    jrepo = JobRepository(db)
    jrepo.add_artifact(jid, "transcript", str(wav))
    jrepo.add_artifact(jid, "chapter_json", str(tdir / "chapters.json"))  # ไม่_exists ก็ยังเก็บ temp dir
    jrepo.add_artifact(jid, "notes", str(stray))

    plan = plan_job_delete(db, jid)
    assert out in plan.files
    assert stray in plan.files
    assert frames in plan.dirs
    assert tdir in plan.dirs
    assert plan.output_path == str(out)
    assert plan.video_path == str(clip)
    # ไม่มีอะไรซ้ำ
    assert len(plan.all_targets()) == len(set(plan.all_targets()))


def test_delete_removes_files_dirs_and_db_rows_last_video(db, tmp_path):
    jid, vid_id, out, clip = _make_completed_job(db, tmp_path)
    frames = out.parent / f"{out.stem}_frames"
    frames.mkdir()
    (frames / "f1.jpg").write_bytes(b"jpg")
    tdir = tmp_path / "videomd_audio_fake"
    tdir.mkdir()
    (tdir / "audio.wav").write_bytes(b"wav")
    jrepo = JobRepository(db)
    jrepo.add_artifact(jid, "markdown", str(out))
    jrepo.add_artifact(jid, "transcript", str(tdir / "audio.wav"))

    plan = delete_job_with_files(db, jid)

    assert not out.exists()
    assert not frames.exists()
    assert not tdir.exists()
    # DB ว่างทั้ง 3 ตาราง (video เป็น job สุดท้าย)
    assert jrepo.get(jid) is None
    assert db.query("SELECT * FROM artifacts") == []
    assert db.query("SELECT * FROM jobs") == []
    assert db.query("SELECT * FROM videos") == []
    # วิดีโอต้นฉบับต้องยังอยู่ (ผู้ใช้ห้ามลบเงียบ ๆ)
    assert clip.exists()
    assert len(plan.files) + len(plan.dirs) >= 3


def test_source_video_never_deleted_even_if_artifact_points_at_it(db, tmp_path):
    jid, vid_id, out, clip = _make_completed_job(db, tmp_path)
    jrepo = JobRepository(db)
    jrepo.add_artifact(jid, "source", str(clip))  # artifact ผิดปกติชี้ต้นฉบับ

    plan = plan_job_delete(db, jid)
    assert clip not in plan.files
    assert clip not in plan.dirs

    delete_job_with_files(db, jid)
    assert clip.exists()  # ต้นฉบับยังอยู่
    assert not out.exists()


def test_running_job_cannot_be_deleted(db, tmp_path):
    jid, vid_id, out, clip = _make_completed_job(db, tmp_path)
    jrepo = JobRepository(db)
    jrepo.set_state(jid, "transcribing", 0.3)

    with pytest.raises(AppError) as ei:
        plan_job_delete(db, jid)
    assert ei.value.code == "E_JOB_DELETE"
    with pytest.raises(AppError):
        delete_job_with_files(db, jid)
    assert out.exists()  # ไม่มีอะไรถูกลบ


def test_missing_job_raises(db):
    with pytest.raises(AppError) as ei:
        plan_job_delete(db, "job_nope")
    assert ei.value.code == "E_JOB_DELETE"


def test_locked_file_aborts_and_db_untouched(db, tmp_path, monkeypatch):
    """unlink ล้ม (ไฟล์ล็อก/สิทธิ์) → abort ทั้งก้อน + DB row ยังอยู่ครบ."""
    jid, vid_id, out, clip = _make_completed_job(db, tmp_path)

    def boom(self, missing_ok=False):
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "unlink", boom)
    with pytest.raises(AppError) as ei:
        delete_job_with_files(db, jid)
    assert ei.value.code == "E_JOB_DELETE"
    # DB ไม่ถูกแตะ — ผู้ใช้ลองใหม่ได้ไม่เสียสถานะ
    assert JobRepository(db).get(jid) is not None
    assert out.exists()


def test_missing_files_skipped_silently(db, tmp_path):
    """artifact/output ชี้ไฟล์ที่หายไปก่อนแล้ว (process ถูก kill) → ไม่ใช่ error."""
    clip = tmp_path / "src3.mp4"
    clip.write_bytes(b"x" * 512)
    vid = VideoRepository(db).register(clip)
    jrepo = JobRepository(db)
    jid = jrepo.create(vid.video_id).job_id
    jrepo.mark_completed(jid, str(tmp_path / "never_written.md"))
    jrepo.add_artifact(jid, "transcript", str(tmp_path / "videomd_audio_gone" / "a.wav"))

    plan = plan_job_delete(db, jid)
    assert plan.files == []
    assert plan.dirs == []

    delete_job_with_files(db, jid)
    assert JobRepository(db).get(jid) is None
    assert clip.exists()


def test_shared_video_row_kept_while_other_jobs_exist(db, tmp_path):
    """สอง job บนวิดีโอเดียวกัน — ลบอันแรกแล้ว video row ต้องยังอยู่."""
    clip = tmp_path / "src4.mp4"
    clip.write_bytes(b"x" * 512)
    vid = VideoRepository(db).register(clip)
    jrepo = JobRepository(db)
    j1 = jrepo.create(vid.video_id).job_id
    o1 = tmp_path / "a.md"
    o1.write_text("# a\n", encoding="utf-8")
    jrepo.mark_completed(j1, str(o1))
    j2 = jrepo.create(vid.video_id).job_id
    o2 = tmp_path / "b.md"
    o2.write_text("# b\n", encoding="utf-8")
    jrepo.mark_completed(j2, str(o2))

    delete_job_with_files(db, j1)
    assert JobRepository(db).get(j1) is None
    assert not o1.exists()
    assert o2.exists()
    assert VideoRepository(db).get(vid.video_id) is not None


# --- UI layer ---------------------------------------------------------------

pytest.importorskip("PySide6")

from PySide6 import QtWidgets  # noqa: E402

from app.core.config import AppConfig, ProviderConfig  # noqa: E402


@pytest.fixture
def qapp():
    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def _make_page(tmp_path, monkeypatch):
    from app.ui import queue_view

    db = Database(tmp_path / "q.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="m"))
    page = queue_view.QueuePage(cfg)
    return page, db


def test_delete_button_gating_and_confirm_flow(qapp, tmp_path, monkeypatch):
    page, db = _make_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "c.mp4"
        clip.write_bytes(b"x" * 512)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        jid = jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id
        out = tmp_path / "o.md"
        out.write_text("# x\n", encoding="utf-8")
        jrepo.mark_completed(jid, str(out))
        page.refresh()

        # ยังไม่เลือกแถว → ปุ่มปิด
        page.table.clearSelection()
        page._update_buttons()
        assert not page.btn_delete.isEnabled()
        # เลือกแถว → เปิด
        page.table.setCurrentCell(0, 0)
        page._update_buttons()
        assert page.btn_delete.isEnabled()

        # confirm = No → ไม่ลบอะไรเลย
        monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                            staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.No))
        page._delete_selected()
        assert jrepo.get(jid) is not None
        assert out.exists()

        # confirm = Yes → ลบงาน + output + DB row (video row ด้วย — job สุดท้าย)
        monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                            staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes))
        page._delete_selected()
        assert jrepo.get(jid) is None
        assert not out.exists()
        assert clip.exists()  # ต้นฉบับต้องไม่โดนลบ
        assert db.query("SELECT * FROM videos") == []
    finally:
        page._timer.stop()
        page.close()


def test_delete_running_job_shows_warning(qapp, tmp_path, monkeypatch):
    page, db = _make_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "c2.mp4"
        clip.write_bytes(b"x" * 512)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        jid = jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id
        jrepo.set_state(jid, "transcribing", 0.2)
        page.refresh()
        page.table.setCurrentCell(0, 0)

        calls = []
        monkeypatch.setattr(QtWidgets.QMessageBox, "warning",
                            staticmethod(lambda *a, **k: calls.append(a)))
        page._delete_selected()
        assert calls, "งานกำลังรันต้องเด้ง warning (ไม่เด้ง confirm ให้ลบ)"
        assert jrepo.get(jid) is not None
    finally:
        page._timer.stop()
        page.close()
