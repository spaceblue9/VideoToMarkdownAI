"""#51–#53: navigation, stable queue selection and import review (isolated data)."""
from __future__ import annotations

import pytest
from PySide6 import QtCore, QtWidgets

from app.storage.job_repository import JobRepository
from app.storage.video_repository import VideoRepository
from app.ui.import_dialog import ImportPage
from app.ui.queue_view import QueuePage


@pytest.fixture
def queue(qtbot, cfg):
    page = QueuePage(cfg)
    qtbot.addWidget(page)
    yield page
    page._timer.stop()
    page.db.close()


def add_job(page, tmp_path, name="lecture.wav", state="queued"):
    path = tmp_path / name
    path.write_bytes(b"synthetic media")
    video = VideoRepository(page.db).register(path)
    job = JobRepository(page.db).create(video.video_id, provider_id="mock", model_id="demo")
    page.jobs.set_state(job.job_id, state, 0.4 if state == "transcribing" else 0)
    return job


def test_enqueue_opens_queue_not_record(qtbot, cfg, tmp_path, monkeypatch):
    from app.ui.main_window import MainWindow

    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", staticmethod(lambda *a: None))
    window = MainWindow(cfg)
    qtbot.addWidget(window)
    path = tmp_path / "source.wav"
    path.write_bytes(b"synthetic media")
    window.import_page.pending = [path]
    window.import_page._sync_pending()
    window.import_page.btn_enqueue.click()
    assert window.stack.currentWidget() is window.queue_page
    assert window.queue_page.table.rowCount() == 1


def test_unchanged_refresh_reuses_cells_and_bars(queue, tmp_path):
    add_job(queue, tmp_path)
    queue.refresh()
    item = queue.table.item(0, 1)
    bar = queue.table.cellWidget(0, 3)
    queue.table.setCurrentCell(0, 0)
    queue.refresh()
    assert queue.table.item(0, 1) is item
    assert queue.table.cellWidget(0, 3) is bar
    assert queue._selected_job() == queue._job_ids[0]
    assert queue.table.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers


def test_selection_tracks_id_when_rows_reordered(queue, tmp_path, monkeypatch):
    first = add_job(queue, tmp_path, "first.wav")
    add_job(queue, tmp_path, "second.wav")
    queue.refresh()
    queue.table.setCurrentCell(0, 0)
    assert queue._selected_job() == first.job_id
    jobs = queue.jobs.list_all()
    monkeypatch.setattr(queue.jobs, "list_all", lambda: list(reversed(jobs)))
    queue.refresh()
    assert queue.table.currentRow() == 1
    assert queue._selected_job() == first.job_id


def test_removed_selection_does_not_target_next_job(queue, tmp_path):
    first = add_job(queue, tmp_path, "first.wav")
    add_job(queue, tmp_path, "second.wav")
    queue.refresh()
    queue.table.setCurrentCell(0, 0)
    queue.db.execute("DELETE FROM jobs WHERE job_id=?", (first.job_id,))
    queue.refresh()
    assert queue._selected_job() is None
    assert not queue.btn_delete.isEnabled()


def test_filters_search_full_errors_and_clear_hidden_selection(queue, tmp_path):
    job = add_job(queue, tmp_path, state="failed")
    message = "รายละเอียด " * 30 + "unique-tail"
    queue.jobs.set_state(job.job_id, "failed", error_message=message)
    queue.refresh()
    queue.table.setCurrentCell(0, 0)
    queue.search.setText("UNIQUE-TAIL")
    assert not queue.table.isRowHidden(0)
    assert queue.table.item(0, 5).toolTip() == message
    queue.state_filter.setCurrentIndex(queue.state_filter.findData("completed"))
    assert queue.table.isRowHidden(0)
    assert queue._selected_job() is None
    assert "ไม่พบงาน" in queue.empty_hint.text()
    queue.state_filter.setCurrentIndex(0)
    assert not queue.table.isRowHidden(0)


def test_progress_updates_existing_bar_and_preserves_scroll(queue, tmp_path):
    for i in range(25):
        add_job(queue, tmp_path, f"clip{i}.wav")
    queue.resize(900, 600)
    queue.show()
    queue.refresh()
    QtWidgets.QApplication.processEvents()
    queue.table.verticalScrollBar().setValue(12)
    scroll = queue.table.verticalScrollBar().value()
    bar = queue.table.cellWidget(0, 3)
    queue.jobs.set_state(queue._job_ids[0], "transcribing", 0.73)
    queue.refresh()
    assert queue.table.cellWidget(0, 3) is bar
    assert bar.value() == 73
    assert queue.table.verticalScrollBar().value() == scroll


def test_import_review_and_clear_preserve_source(qtbot, cfg, tmp_path):
    page = ImportPage(cfg)
    qtbot.addWidget(page)
    assert not page.btn_enqueue.isEnabled()
    source = tmp_path / "record.wav"
    source.write_bytes(b"synthetic media")
    page._on_dl_done(str(source))
    page._on_dl_done(str(source))
    assert page.pending == [source]
    assert page.pending_list.count() == 1
    assert page.pending_list.item(0).toolTip() == str(source)
    assert page.btn_enqueue.isEnabled()
    page.btn_clear.click()
    assert source.read_bytes() == b"synthetic media"
    assert not page.pending
    assert not page.btn_enqueue.isEnabled()
    assert page.pending_list.item(0).flags() == QtCore.Qt.ItemFlag.NoItemFlags


def test_import_empty_folder_disables_enqueue(qtbot, cfg, tmp_path, monkeypatch):
    page = ImportPage(cfg)
    qtbot.addWidget(page)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", staticmethod(lambda *a: str(tmp_path)))
    page._choose_folder()
    assert not page.pending
    assert not page.btn_enqueue.isEnabled()


def test_window_fits_laptop_with_large_font(qtbot, cfg, monkeypatch):
    import os
    from pathlib import Path

    from PySide6 import QtGui

    from app.ui.main_window import MainWindow

    font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for font in ("segoeui.ttf", "tahoma.ttf"):
        if (font_dir / font).exists():
            QtGui.QFontDatabase.addApplicationFont(str(font_dir / font))
    if not QtGui.QFontDatabase.families():
        pytest.skip("No fonts for layout check")
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    cfg.ui_font_scale = 1.5
    window = MainWindow(cfg)
    qtbot.addWidget(window)
    window.resize(1200, 800)
    window.show()
    QtWidgets.QApplication.processEvents()
    assert window.width() <= 1200
    assert window.height() <= 800
