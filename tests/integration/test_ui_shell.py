"""PySide6 shell smoke test (T005 gate) — offscreen, no display required."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_main_window_constructs_offscreen(qapp, cfg, monkeypatch):
    # keep keyring/credential access out of the smoke test
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")
    from app.ui.main_window import MainWindow

    win = MainWindow(cfg)
    try:
        assert "Video to Markdown AI" in win.windowTitle()
        assert win.nav.count() == 6  # Round 3: +Record
        assert win.stack.count() == 6
        assert win.centralWidget() is not None
        qapp.processEvents()
    finally:
        win.close()


def test_navigation_switches_pages(qapp, cfg, monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")
    from app.ui.main_window import MainWindow

    win = MainWindow(cfg)
    try:
        for row in range(6):
            win.nav.setCurrentRow(row)
            qapp.processEvents()
            assert win.stack.currentIndex() == row
    finally:
        win.close()


def test_mock_provider_not_in_production_registry():
    from app.core.config import ProviderConfig
    from app.core.errors import ProviderConfigError
    from app.providers.manager import create_provider, known_provider_ids

    ids = known_provider_ids()
    assert "mock" not in ids  # test-only double must never be producible
    assert {"openwebui", "ollama", "lmstudio", "openrouter"} <= set(ids)
    with pytest.raises(ProviderConfigError):
        create_provider(ProviderConfig(provider_id="mock", model_id="m"))
