"""Settings page (T305 area) — regression for dropped ca_bundle_path (bug #25)."""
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


def test_settings_page_carries_ca_bundle_path(qapp):
    """บั๊ก #25+#26 (manual check 2026-12-14): หน้า Settings เดิม (ก) ไม่มีช่อง CA
    และ _current_config() ทำ ca_bundle_path หายทุกครั้งที่ผู้ใช้กดบันทึก
    (ข) ไม่ pre-select provider ตาม cfg — เปิดมาจะโชว์ตัวแรกใน list (lmstudio)
    ถ้าผู้ใช้กดบันทึกโดยไม่แตะ combo จะ overwrite config ด้วย provider ผิด+ฟิลด์ว่าง."""
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(provider=ProviderConfig(
        provider_id="openwebui", base_url="https://x", model_id="m",
        ca_bundle_path=r"C:\certs\ca.pem"))
    page = ProviderSettingsPage(cfg)
    # #26: combo ต้องเลือกตาม cfg/provider ไม่ใช่ตัวแรกใน list
    assert page.provider.currentData() == "openwebui"
    # prefill ตอนโหลด
    assert page.base_url.text() == "https://x"
    assert page.ca.text() == r"C:\certs\ca.pem"
    # ไม่หายตอนประกอบ config ใหม่ (save path)
    pc = page._current_config()
    assert pc.ca_bundle_path == r"C:\certs\ca.pem"
    assert pc.provider_id == "openwebui"


def test_settings_page_ca_edit_roundtrip(qapp, tmp_path):
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(provider=ProviderConfig(provider_id="ollama",
                                            base_url="http://127.0.0.1:11434",
                                            model_id="m", allow_insecure_http=True))
    page = ProviderSettingsPage(cfg)
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("dummy", encoding="utf-8")
    page.ca.setText(str(ca_file))
    pc = page._current_config()
    assert pc.ca_bundle_path == str(ca_file)
    # simulate save: apply to cfg then reload into a fresh page
    cfg.provider = pc
    page2 = ProviderSettingsPage(cfg)
    assert page2.ca.text() == str(ca_file)
