"""Import offers alternative sources, with no repeated file-picker step."""
from pathlib import Path

import pytest
from PySide6 import QtCore, QtGui, QtWidgets

from app.ui.import_dialog import ImportPage


@pytest.fixture
def page(qtbot, cfg):
    widget = ImportPage(cfg)
    qtbot.addWidget(widget)
    widget.show()
    yield widget
    widget.db.close()


def test_sources_show_only_the_relevant_controls(page):
    assert page.btn_files.isVisible()
    assert not page.yt_url.isVisible()
    page.source_tabs.setCurrentIndex(1)
    assert page.yt_url.isVisible()
    assert not page.btn_files.isVisible()
    assert not page.btn_folder.isVisible()
    assert "ไม่ต้องเลือกไฟล์" in page.pending_list.item(0).text()


def test_switching_sources_preserves_separate_lists(page, tmp_path):
    local = tmp_path / "local.wav"
    youtube = tmp_path / "download.webm"
    local.write_bytes(b"local synthetic")
    youtube.write_bytes(b"youtube synthetic")
    page.pending = [local]
    page._sync_pending()
    page.source_tabs.setCurrentIndex(1)
    assert not page.pending
    page._on_dl_done(str(youtube))
    assert page.pending == [youtube]
    page.source_tabs.setCurrentIndex(0)
    assert page.pending == [local]
    page._clear_pending()
    page.source_tabs.setCurrentIndex(1)
    assert page.pending == [youtube]
    assert local.exists() and youtube.exists()


def test_youtube_download_can_enqueue_without_file_picker(page, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("YouTube flow must not open a local file picker")

    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileNames", staticmethod(forbidden))
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", staticmethod(lambda *a: None))
    page.source_tabs.setCurrentIndex(1)
    downloaded = tmp_path / "download.webm"
    downloaded.write_bytes(b"synthetic download")
    page._on_dl_done(str(downloaded))
    assert page.btn_enqueue.isEnabled()
    page.btn_enqueue.click()
    from app.storage.job_repository import JobRepository

    jobs = JobRepository(page.db).list_all()
    assert len(jobs) == 1
    assert jobs[0].state == "queued"
    assert not page.pending


def test_source_cannot_change_during_download(page):
    page.source_tabs.setCurrentIndex(1)
    page._dl_worker = object()
    page.source_tabs.setCurrentIndex(0)
    assert page.source_tabs.currentIndex() == 1
    assert page._source_mode == 1
    page._dl_reset()
    page.source_tabs.setCurrentIndex(0)
    assert page._source_mode == 0


def test_drop_in_youtube_mode_goes_to_local_source(page, tmp_path):
    local = tmp_path / "dropped.wav"
    local.write_bytes(b"synthetic media")
    page.source_tabs.setCurrentIndex(1)
    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl.fromLocalFile(str(local))])
    event = QtGui.QDropEvent(QtCore.QPointF(10, 10), QtCore.Qt.DropAction.CopyAction,
                            mime, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    page.dropEvent(event)
    assert page.source_tabs.currentIndex() == 0
    assert page.pending == [Path(local)]
