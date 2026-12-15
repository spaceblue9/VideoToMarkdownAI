"""Round 2 (Meetily-inspired): เลือกโมเดล STT ได้ใน Settings + wizard.

Regression coverage:
- available_stt_models() สแกน tools/models/faster-whisper-* (dev + frozen layout)
- การ์ด STT ใน Settings: เติม combo จากโมเดลที่พบ, pre-select ตาม cfg,
  ค่าที่เลือกไม่พบในเครื่องยังคงเสนอพร้อมคำอธิบาย, เปลี่ยนแล้ว persist ทันที
- wizard เติมโมเดลที่พบในเครื่องเพิ่มจาก STT_CHOICES
"""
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


@pytest.fixture(autouse=True)
def _no_keyring(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")


@pytest.fixture
def fake_models_root(tmp_path, monkeypatch):
    """จำลอง resource_root ที่มี tools/models/ มีโมเดล 2 ตัว + โฟลเดอร์ที่ไม่ใช่โมเดล."""
    root = tmp_path / "resources"
    models = root / "tools" / "models"
    (models / "faster-whisper-small").mkdir(parents=True)
    (models / "faster-whisper-medium").mkdir(parents=True)
    (models / "not-a-model").mkdir()
    (models / "stray.txt").write_text("x", encoding="ascii")
    monkeypatch.setattr("app.core.paths.resource_root", lambda: root)
    return root


def test_available_stt_models_lists_detected(fake_models_root):
    from app.transcription.whisper_engine import available_stt_models

    assert available_stt_models() == ["medium", "small"]


def test_available_stt_models_empty_when_no_dir(tmp_path, monkeypatch):
    from app.transcription.whisper_engine import available_stt_models

    monkeypatch.setattr("app.core.paths.resource_root", lambda: tmp_path / "nowhere")
    assert available_stt_models() == []


def test_settings_stt_card_lists_detected_and_preselects(qapp, fake_models_root):
    from app.core.config import AppConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(stt_model="medium")
    page = ProviderSettingsPage(cfg)
    values = [page.stt_model.itemData(i) for i in range(page.stt_model.count())]
    # โมเดลที่พบต้องอยู่ใน combo (ไม่ซ้ำ)
    assert "small" in values and values.count("small") == 1
    assert values.count("medium") == 1
    # pre-select ตาม cfg
    assert page.stt_model.currentData() == "medium"


def test_settings_stt_selection_persists(qapp, fake_models_root):
    from app.core.config import AppConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(stt_model="small")
    cfg.save()
    page = ProviderSettingsPage(cfg)
    idx = page.stt_model.findData("medium")
    page.stt_model.setCurrentIndex(idx)
    # เลือกแล้ว persist ทันทีใน memory + บนดิสก์
    assert cfg.stt_model == "medium"
    reloaded = AppConfig.load()
    assert reloaded.stt_model == "medium"


def test_settings_stt_configured_missing_locally_still_listed(qapp, fake_models_root, tmp_path):
    """ค่าที่ config เลือกไว้แต่ไม่มีในเครื่อง ต้องยังอยู่ใน combo พร้อมคำอธิบาย."""
    from app.core.config import AppConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(stt_model="large-v3")  # ไม่พบใน fake root
    page = ProviderSettingsPage(cfg)
    idx = page.stt_model.findData("large-v3")
    assert idx >= 0
    label = page.stt_model.itemText(idx)
    assert "ไม่พบในเครื่อง" in label
    assert page.stt_model.currentData() == "large-v3"


def test_wizard_stt_combo_includes_detected_models(qapp, fake_models_root):
    from app.ui.first_run import STT_CHOICES, build_wizard

    wiz = build_wizard()
    combo = wiz.stt_combo
    values = [combo.itemData(i) for i in range(combo.count())]
    base = [v for v, _ in STT_CHOICES]
    # STT_CHOICES เดิมยังอยู่ครบ + โมเดลที่พบเพิ่มเข้ามา (ไม่ซ้ำ)
    for v in base:
        assert v in values
    assert "medium" in values and "small" in values
    assert len(values) == len(set(values))
