"""Round 1 (อ้างอิง Meetily) — regression tests สำหรับฟีเจอร์ใหม่:

A1 แท็บ Transcript (sidecar json + คลิก timestamp → videomd seek)
A2 คัดลอก / Export (.txt/.html) / รันซ้ำ (Re-run + AC-18 confirm + overwrite set)
A3 drag-and-drop ไฟล์/โฟลเดอร์ MP4 เข้าหน้า Import
A4 ขนาดฟอนต์ทั้งแอป (Settings → การแสดงผล) + โครง section card
"""
from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402


@pytest.fixture
def qapp():
    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


# ---------------------------------------------------------------------------
# A4: ขนาดฟอนต์ + โครง Settings
# ---------------------------------------------------------------------------
def test_font_scale_choice_applies_saves_and_presets(qapp, cfg):
    from app.ui.provider_settings import ProviderSettingsPage

    page = ProviderSettingsPage(cfg)
    assert page.font_scale.currentData() == 1.0  # cfg เริ่มต้น = ปกติ

    base = qapp.font()
    base.setPointSizeF(11.0)
    qapp.setFont(base)

    page.font_scale.setCurrentIndex(page.font_scale.findData(1.3))  # "ใหญ่ขึ้น" = 1.3
    assert cfg.ui_font_scale == pytest.approx(1.3)
    assert qapp.font().pointSizeF() == pytest.approx(11.0 * 1.3)
    saved = json.loads(cfg.config_path.read_text(encoding="utf-8"))
    assert saved["ui_font_scale"] == pytest.approx(1.3)

    # pre-select จาก cfg ตอนเปิดหน้าใหม่ (ใหญ่ที่สุด = 1.5)
    cfg.ui_font_scale = 1.5
    page2 = ProviderSettingsPage(cfg)
    assert page2.font_scale.currentData() == 1.5


def test_font_scale_bug38_stylesheet_carries_font_size(qapp, cfg):
    """บั๊ก #38: ผู้ใช้เปลี่ยนขนาดฟอนต์ใน Settings แล้ว'ไม่เห็นเปลี่ยนเลย'.

    ต้นเหตุ: QSS กติกา ``* { font-family }`` บังคับให้ widget ทุกตัว resolve
    ฟอนต์จาก stylesheet ล้วน — ขนาดที่ไม่ได้ระบุใน QSS ตกกลับ default 9pt
    ไม่สืบทอดจาก QApplication.setFont → การตั้ง font อย่างเดียวไม่มีผลกับ UI
    วิธีแก้ที่ได้ผล: ฝัง font-size ใน QSS เอง + re-apply stylesheet ทุกครั้ง
    ที่สเกลเปลี่ยน (เทสต์เดิมวัดแค่ qapp.font() จึงผ่านทั้งที่ UI ไม่เปลี่ยน)
    """
    from app.ui import theme
    from app.ui.provider_settings import ProviderSettingsPage

    theme.apply_font_scale(qapp, 1.0)
    assert "font-size: 11pt" in qapp.styleSheet()

    page = ProviderSettingsPage(cfg)
    page.font_scale.setCurrentIndex(page.font_scale.findData(1.5))
    # ต้องทั้ง font ของ app และ QSS (ตัวที่ widget จริงใช้ render)
    assert qapp.font().pointSizeF() == pytest.approx(16.5)
    assert "font-size: 16.5pt" in qapp.styleSheet()
    # bound: scale clamp 0.75..2.0 → pt clamp 9..22 (BASE 11pt × 2.0)
    theme.apply_font_scale(qapp, 99.0)
    assert "font-size: 22pt" in qapp.styleSheet()
    theme.apply_font_scale(qapp, 0.1)
    assert "font-size: 9pt" in qapp.styleSheet()


def test_settings_keeps_all_provider_widgets(qapp, cfg):
    """A4 re-layout ต้องไม่ทำชื่อ widget เดิมหายไป (กติกา: tests เก่ายังใช้ได้)."""
    from app.ui.provider_settings import ProviderSettingsPage

    page = ProviderSettingsPage(cfg)
    for name in ("provider", "base_url", "api_prefix", "model", "ca", "proxy",
                 "key_edit", "timeout", "cloud_optin", "allow_http", "btn_save",
                 "btn_test", "btn_models", "btn_test_summary", "btn_export",
                 "btn_import", "log", "font_scale"):
        assert hasattr(page, name), f"หาย: {name}"


# ---------------------------------------------------------------------------
# A1: แท็บ Transcript
# ---------------------------------------------------------------------------
SIDECAR = {
    "schema_version": 1,
    "video_id": "vid_abc123",
    "duration_seconds": 100.0,
    "language": "th",
    "segments": [
        {"id": 0, "start": 0.0, "end": 5.0, "text": "สวัสดี"},
        {"id": 1, "start": 12.0, "end": 20.0, "text": "เนื้อหาท่อนที่สอง"},
        {"id": 2, "start": 75.0, "end": 80.0, "text": "   "},  # text ว่าง → ข้าม
    ],
}


def _make_doc(tmp_path, with_sidecar=True):
    md = tmp_path / "lesson.md"
    md.write_text("# บททดสอบ\n", encoding="utf-8")
    if with_sidecar:
        side = tmp_path / "lesson.transcript.json"
        side.write_text(json.dumps(SIDECAR, ensure_ascii=False), encoding="utf-8")
    return md


def test_transcript_tab_loads_segments_and_seeks(qapp, cfg, tmp_path, monkeypatch):
    from app.ui.markdown_preview import PreviewPage

    calls: list[str] = []
    monkeypatch.setattr("app.player.open_url.handle_open_url",
                        lambda uri, c, gui=False: calls.append(uri) or 0)
    md = _make_doc(tmp_path)
    page = PreviewPage(cfg)
    try:
        page.load_file(str(md))
        assert page.tabs.currentIndex() == 0  # เปิดมาที่แท็บเอกสาร
        assert page.transcript_list.count() == 2  # ท่อน text ว่างถูกข้าม
        assert page.transcript_list.item(0).text().startswith("00:00:00")
        assert "00:00:12" in page.transcript_list.item(1).text()
        # คลิกท่อนที่ 2 → เปิดวิดีโอที่วินาที 12
        page.transcript_list.itemClicked.emit(page.transcript_list.item(1))
        assert calls == ["videomd://open?id=vid_abc123&t=12"]
    finally:
        page.close()


def test_transcript_missing_sidecar_shows_hint(qapp, cfg, tmp_path):
    from app.ui.markdown_preview import PreviewPage

    md = _make_doc(tmp_path, with_sidecar=False)
    page = PreviewPage(cfg)
    try:
        page.load_file(str(md))
        assert page.transcript_list.count() == 0
        assert "ไม่พบไฟล์ transcript" in page.transcript_hint.text()
    finally:
        page.close()


# ---------------------------------------------------------------------------
# A2: คัดลอก + Export
# ---------------------------------------------------------------------------
def test_copy_button_puts_editor_text_on_clipboard(qapp, cfg, tmp_path):
    from app.ui.markdown_preview import PreviewPage

    md = _make_doc(tmp_path)
    page = PreviewPage(cfg)
    try:
        page.load_file(str(md))
        page.editor.setPlainText("เนื้อหาคัดลอก ทดสอบ")
        page.btn_copy.click()
        assert qapp.clipboard().text() == "เนื้อหาคัดลอก ทดสอบ"
    finally:
        page.close()


@pytest.mark.parametrize("suffix,expect", [
    (".txt", "# หัวข้อ"),
    (".html", "<html"),
])
def test_export_txt_and_html(qapp, cfg, tmp_path, monkeypatch, suffix, expect):
    from app.ui.markdown_preview import PreviewPage

    out = tmp_path / f"exported{suffix}"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(out), "")))
    md = _make_doc(tmp_path)
    page = PreviewPage(cfg)
    try:
        page.load_file(str(md))
        page.editor.setPlainText("# หัวข้อ\nmarkdown ตรงทดสอบ")
        page.btn_export.click()
        text = out.read_text(encoding="utf-8")
        assert expect in text
        if suffix == ".txt":
            assert "markdown ตรง" in text
        # ไฟล์ .md ต้นฉบับไม่ถูกแตะ
        assert md.read_text(encoding="utf-8") == "# บททดสอบ\n"
    finally:
        page.close()


# ---------------------------------------------------------------------------
# A2: รันซ้ำ (Re-run) ในหน้า Queue
# ---------------------------------------------------------------------------
def _make_queue_page(tmp_path, monkeypatch):
    from app.core.config import AppConfig, ProviderConfig
    from app.storage.db import Database
    from app.ui import queue_view

    db = Database(tmp_path / "rerun.db")
    monkeypatch.setattr(queue_view, "Database", lambda: db)
    cfg = AppConfig(output_dir=str(tmp_path / "out"),
                    provider=ProviderConfig(provider_id="mock", model_id="m"))
    page = queue_view.QueuePage(cfg)
    return page, db


@pytest.fixture
def _yes_dialog(monkeypatch):
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes))
    monkeypatch.setattr(QtWidgets.QMessageBox, "information",
                        staticmethod(lambda *a, **k: None))


def test_rerun_resets_state_and_marks_overwrite(qapp, tmp_path, monkeypatch, _yes_dialog):
    from app.storage.job_repository import JobRepository
    from app.storage.video_repository import VideoRepository

    page, db = _make_queue_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "v.mp4"
        clip.write_bytes(b"x" * 128)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        out = tmp_path / "o.md"
        out.write_text("# old\n", encoding="utf-8")
        jid = _complete(jrepo, vid.video_id, out)
        page.refresh()
        page.table.setCurrentCell(0, 0)
        assert page.btn_rerun.isEnabled()
        # ไม่มี worker → ไม่ต้อง spawn ในเทสต์นี้
        monkeypatch.setattr(page, "_has_active_worker", lambda: True)
        page.btn_rerun.click()
        assert jrepo.get(jid).state == "queued"
        assert jid in page._rerun_overwrite
    finally:
        page._timer.stop()
        page.close()


def _complete(jrepo, video_id, out):
    jid = jrepo.create(video_id, provider_id="mock", model_id="m").job_id
    jrepo.mark_completed(jid, str(out))
    return jid


def test_rerun_disabled_while_running(qapp, tmp_path, monkeypatch):
    from app.storage.job_repository import JobRepository
    from app.storage.video_repository import VideoRepository

    page, db = _make_queue_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "v2.mp4"
        clip.write_bytes(b"x" * 128)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        jid = jrepo.create(vid.video_id, provider_id="mock", model_id="m").job_id
        jrepo.set_state(jid, "transcribing", 0.5)
        page.refresh()
        page.table.setCurrentCell(0, 0)
        assert not page.btn_rerun.isEnabled()
    finally:
        page._timer.stop()
        page.close()


def test_rerun_spawns_worker_with_shared_overwrite_set(qapp, tmp_path, monkeypatch,
                                                       _yes_dialog):
    import app.core.jobs as jobs_mod
    from app.storage.job_repository import JobRepository
    from app.storage.video_repository import VideoRepository

    created: list = []

    class _FakeWorker(QtCore.QRunnable):
        def __init__(self, cfg, db, overwrite_job_ids=None):
            super().__init__()
            self.overwrite = overwrite_job_ids
            created.append(self)

        def run(self):  # noqa: D102 — no-op worker
            pass

        def wait_finished(self, timeout=None) -> bool:
            return True

        class _Cb:
            def connect(self, fn):
                pass

        finished_all = _Cb()

    monkeypatch.setattr(jobs_mod, "QueueWorker", _FakeWorker)
    page, db = _make_queue_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "v3.mp4"
        clip.write_bytes(b"x" * 128)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        out = tmp_path / "o3.md"
        out.write_text("# old\n", encoding="utf-8")
        jid = _complete(jrepo, vid.video_id, out)
        page.refresh()
        page.table.setCurrentCell(0, 0)
        monkeypatch.setattr(page, "_has_active_worker", lambda: False)
        page.btn_rerun.click()
        assert len(created) == 1
        assert created[0].overwrite is page._rerun_overwrite  # แชร์ set เดียวกัน
        assert jid in page._rerun_overwrite
        assert jrepo.get(jid).state == "queued"
    finally:
        page._timer.stop()
        page.close()


def test_rerun_cancelled_dialog_keeps_state(qapp, tmp_path, monkeypatch):
    from app.storage.job_repository import JobRepository
    from app.storage.video_repository import VideoRepository

    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.No))
    page, db = _make_queue_page(tmp_path, monkeypatch)
    try:
        clip = tmp_path / "v4.mp4"
        clip.write_bytes(b"x" * 128)
        vid = VideoRepository(db).register(clip)
        jrepo = JobRepository(db)
        out = tmp_path / "o4.md"
        out.write_text("# old\n", encoding="utf-8")
        jid = _complete(jrepo, vid.video_id, out)
        page.refresh()
        page.table.setCurrentCell(0, 0)
        monkeypatch.setattr(page, "_has_active_worker", lambda: True)
        page.btn_rerun.click()
        assert jrepo.get(jid).state == "completed"  # ไม่ถูกแตะ
        assert not page._rerun_overwrite
    finally:
        page._timer.stop()
        page.close()


# ---------------------------------------------------------------------------
# A3: drag-and-drop หน้า Import
# ---------------------------------------------------------------------------
def _drop(page, paths):
    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(str(p)) for p in paths])
    ev = QtGui.QDropEvent(QtCore.QPoint(10, 10), QtCore.Qt.DropAction.CopyAction, mime,
                          QtCore.Qt.MouseButton.LeftButton,
                          QtCore.Qt.KeyboardModifier.NoModifier)
    page.dropEvent(ev)


def test_drop_files_and_folder(qapp, cfg, tmp_path):
    from app.ui.import_dialog import ImportPage

    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "skip.txt").write_bytes(b"x")
    sub = tmp_path / "videos"
    sub.mkdir()
    (sub / "b.mp4").write_bytes(b"x")
    page = ImportPage(cfg)
    try:
        _drop(page, [tmp_path / "a.mp4", tmp_path / "skip.txt", sub])
        names = sorted(p.name for p in page.pending)
        assert names == ["a.mp4", "b.mp4"]  # .txt ถูกกรอง, โฟลเดอร์สแกนย่อย
        assert "2" in page.files_label.text()
    finally:
        page.close()


def test_drop_non_media_shows_info_and_keeps_pending(qapp, cfg, tmp_path, monkeypatch):
    from app.ui.import_dialog import ImportPage

    shown: list = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "information",
                        staticmethod(lambda *a, **k: shown.append(a[2] if len(a) > 2 else "")))
    (tmp_path / "note.txt").write_bytes(b"x")
    page = ImportPage(cfg)
    try:
        _drop(page, [tmp_path / "note.txt"])
        assert page.pending == []
        assert shown  # มีข้อความแจ้งผู้ใช้
    finally:
        page.close()
