"""Workspace controls preserve documents while changing available screen space."""
from __future__ import annotations

import logging
import sys
from types import SimpleNamespace

import pytest
from PySide6 import QtCore, QtWidgets


@pytest.fixture
def window(qtbot, cfg, monkeypatch):
    from app.ui.main_window import MainWindow

    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    win = MainWindow(cfg)
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    win.activateWindow()
    QtWidgets.QApplication.processEvents()
    yield win
    win.queue_page._timer.stop()


def test_sidebar_toggle_returns_space_and_keeps_editor(window, qtbot):
    window.nav.setCurrentRow(window.stack.indexOf(window.preview_page))
    window.preview_page.editor.setPlainText("# งานที่ยังไม่ได้บันทึก\nข้อความของเอก")
    QtWidgets.QApplication.processEvents()
    original = window.content_scroll.viewport().width()
    window.btn_sidebar.click()
    QtWidgets.QApplication.processEvents()
    assert window.sidebar.isHidden()
    assert window.btn_sidebar.isVisible()
    assert window.btn_sidebar.text() == "แสดงเมนู"
    assert window.content_scroll.viewport().width() >= original + 240
    assert window.stack.currentWidget() is window.preview_page
    assert "ข้อความของเอก" in window.preview_page.editor.toPlainText()
    assert window.preview_page._dirty
    # Shortcut restores navigation even with the editor focused.
    window.preview_page.editor.setFocus()
    QtWidgets.QApplication.processEvents()
    qtbot.keyClick(window.preview_page.editor, QtCore.Qt.Key.Key_B,
                   modifier=QtCore.Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: not window.sidebar.isHidden())
    assert window.btn_sidebar.isChecked()
    assert window.btn_sidebar.text() == "ซ่อนเมนู"


@pytest.mark.parametrize("scale,pt", [(0.8, 9.0), (0.9, 9.9)])
def test_smaller_fonts_apply_and_survive_reopen(qtbot, cfg, scale, pt):
    from app.core.config import AppConfig
    from app.ui.provider_settings import ProviderSettingsPage

    page = ProviderSettingsPage(cfg)
    qtbot.addWidget(page)
    index = page.font_scale.findData(scale)
    assert index >= 0
    page.font_scale.setCurrentIndex(index)
    assert cfg.ui_font_scale == pytest.approx(scale)
    assert QtWidgets.QApplication.instance().font().pointSizeF() == pytest.approx(pt)
    loaded = AppConfig.load(cfg.config_path)
    assert loaded.ui_font_scale == pytest.approx(scale)
    reopened = ProviderSettingsPage(loaded)
    qtbot.addWidget(reopened)
    assert reopened.font_scale.currentData() == pytest.approx(scale)


def test_gui_entry_opens_maximized(cfg, monkeypatch):
    from app.main import _run_gui

    events = []
    fake_app = SimpleNamespace(setApplicationName=lambda _: None, exec=lambda: 0)
    fake_window = SimpleNamespace(showMaximized=lambda: events.append("maximized"))
    saved_hook = sys.excepthook
    try:
        with monkeypatch.context() as scoped:
            scoped.setattr(QtWidgets, "QApplication", lambda _: fake_app)
            scoped.setattr("app.ui.theme.apply_theme", lambda _: None)
            scoped.setattr("app.ui.first_run.run_first_run_wizard", lambda: None)
            scoped.setattr("app.core.config.AppConfig.load", lambda: cfg)
            scoped.setattr("app.ui.main_window.MainWindow", lambda _: fake_window)
            assert _run_gui(logging.getLogger("workspace-test")) == 0
            assert events == ["maximized"]
    finally:
        sys.excepthook = saved_hook


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_maximized_toggle_keeps_status_and_restore_button_in_client_rect(window, scale):
    from app.ui.theme import apply_font_scale

    apply_font_scale(QtWidgets.QApplication.instance(), scale)
    window.showMaximized()
    QtWidgets.QApplication.processEvents()
    geometry = window.geometry()
    for checked in (False, True, False, True, False):
        window.btn_sidebar.setChecked(checked)
        QtWidgets.QApplication.processEvents()
        assert window.isMaximized()
        assert window.geometry() == geometry
        for control in (window.statusBar(), window.btn_sidebar):
            assert control.isVisible()
            point = control.mapTo(window, QtCore.QPoint(0, 0))
            rect = QtCore.QRect(point, control.size())
            assert window.rect().contains(rect), (window.rect(), rect)
            screen = window.screen().availableGeometry()
            assert screen.contains(control.mapToGlobal(control.rect().bottomRight())), screen
        assert window.btn_sidebar.parentWidget() is window.workspace_header
        # The header cannot scroll away with the source/editor page.
        window.content_scroll.verticalScrollBar().setValue(100000)
        assert window.btn_sidebar.mapTo(window, QtCore.QPoint(0, 0)).y() >= 0
