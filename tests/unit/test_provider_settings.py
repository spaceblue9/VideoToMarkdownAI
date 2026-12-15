"""Settings page (T305 area) — regression for dropped ca_bundle_path (bug #25)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

# capture the real user config location at import time (before autouse isolation)
_REAL_CONFIG = Path(os.environ.get("LOCALAPPDATA", "")) / "VideoToMarkdownAI" / "config.json"


def _stat(p: Path):
    try:
        st = p.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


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


def test_switch_provider_loads_own_values_not_stale(qapp):
    """บั๊ก #34 (ผู้ใช้พบ 2026-12-14): สลับ Provider เป็น OpenRouter แล้วช่อง
    Base URL/Model ID/CA ยังค้างค่าของ OpenWebUI เดิม → ต้องโหลดค่าของ provider
    ใหม่ (default https://openrouter.ai, ฟิลด์อื่นว่าง) และสลับกลับไปค่าเดิมไม่หาย"""
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(provider=ProviderConfig(
        provider_id="openwebui", base_url="https://172.29.84.14",
        model_id="vllm/Qwen/Qwen4-35B-A3B-FP8",
        ca_bundle_path=r"D:\certs\ca.pem"))
    page = ProviderSettingsPage(cfg)

    # สลับไป openrouter → ค่าต้องเป็นของ openrouter ไม่ใช่ค่าค้าง
    idx = page.provider.findData("openrouter")
    page.provider.setCurrentIndex(idx)
    assert page.base_url.text() == "https://openrouter.ai"
    assert page.model.text() == ""
    assert page.ca.text() == ""
    assert page.cloud_optin.isChecked() is False  # ต้องให้ผู้ใช้ติ๊กเอง (opt-in)

    # สลับกลับ openwebui → ค่าเดิมครบ (ไม่หาย)
    page.provider.setCurrentIndex(page.provider.findData("openwebui"))
    assert page.base_url.text() == "https://172.29.84.14"
    assert page.model.text() == "vllm/Qwen/Qwen4-35B-A3B-FP8"
    assert page.ca.text() == r"D:\certs\ca.pem"


def test_profile_survives_save_and_reload(qapp):
    """บั๊ก #34: provider ที่สลับออกไปต้องถูก snapshot ลง provider_profiles
    และโหลดกลับได้แม้ reopen หน้า (persist ผ่าน cfg.save)"""
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(provider=ProviderConfig(
        provider_id="openwebui", base_url="https://x.local", model_id="m1"))
    page = ProviderSettingsPage(cfg)
    page.provider.setCurrentIndex(page.provider.findData("openrouter"))
    page.base_url.setText("")  # (default ถูกใส่ไว้แล้ว)
    page.model.setText("deepseek/deepseek-chat-v3-0324:free")
    page.btn_save.click()

    # save แล้ว: active = openrouter + มี snapshot ของ openwebui เดิม
    assert cfg.provider.provider_id == "openrouter"
    assert cfg.provider.model_id == "deepseek/deepseek-chat-v3-0324:free"
    assert cfg.provider_profiles["openwebui"]["base_url"] == "https://x.local"

    # reopen หน้า (cfg เดิม) → สลับกลับไป openwebui ต้องเห็นค่าจาก profile
    page2 = ProviderSettingsPage(cfg)
    page2.provider.setCurrentIndex(page2.provider.findData("openwebui"))
    assert page2.base_url.text() == "https://x.local"
    assert page2.model.text() == "m1"


def test_settings_page_proxy_roundtrip(qapp):
    """บั๊ก #35: หน้า Settings ต้องมีช่อง Proxy URL + carry ผ่าน save/reload"""
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    cfg = AppConfig(provider=ProviderConfig(
        provider_id="openrouter", base_url="https://openrouter.ai", model_id="m",
        cloud_opt_in=True, proxy_url="http://muproxy-basic.mahidol:8080"))
    page = ProviderSettingsPage(cfg)
    assert page.proxy.text() == "http://muproxy-basic.mahidol:8080"
    page.proxy.setText("http://other:3128")
    pc = page._current_config()
    assert pc.proxy_url == "http://other:3128"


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


def test_settings_save_never_touches_real_user_config(qapp):
    """บั๊ก #40 (manual check 2026-12-15): ผู้ใช้แจ้ง "config หายทุกทีปรับโปรแกรม" —
    ต้นเหตุคือเทสต์นี้แบบเดิม (กด btn_save โดยไม่ isolate) เขียนทับ
    config.json จริงของผู้ใช้ทุกครั้งที่รัน pytest (ship pipeline รันทุก release)
    เทสต์นี้ล็อกว่า กด save แล้วไฟล์จริงต้องไม่ถูกแตะ (mtime/size เดิม)"""
    from app.core.config import AppConfig, ProviderConfig
    from app.ui.provider_settings import ProviderSettingsPage

    before = _stat(_REAL_CONFIG)
    cfg = AppConfig(provider=ProviderConfig(
        provider_id="openwebui", base_url="https://x.local", model_id="m1"))
    page = ProviderSettingsPage(cfg)
    page.btn_save.click()
    # file จริง (ถ้ามี) ต้องไม่ถูกเขียนโดยเทสต์
    assert _stat(_REAL_CONFIG) == before
