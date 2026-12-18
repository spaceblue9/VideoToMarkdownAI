"""เทสต์ base provider — โฟกัสบั๊ก #58: ห้ามสืบทอด system/env proxy แบบเงียบ ๆ.

เคสจริง 2026-12-18: เครื่องผู้ใช้มี WinINET proxy (muproxy-basic.mahidol:8080)
เปิดอยู่ → httpx trust_env=True (default) อ่าน registry ผ่าน urllib.getproxies()
→ ส่งทุก request ผ่าน MITM proxy → ERR19 "self-signed certificate in certificate
chain" ทั้งที่ช่อง Proxy ในฟอร์มว่างเปล่าและ browser ใช้ได้ (browser ข้ามผ่าน
ProxyOverride แต่ httpx ไม่ลิสต์นั้น)
"""
from __future__ import annotations

import sys
import types

import pytest

from app.providers.base import detect_system_proxy, http_client


def _spy_async_client(monkeypatch, captured):
    import httpx

    real = httpx.AsyncClient

    def spy(**kwargs):
        captured.clear()
        captured.update(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", spy)


def test_http_client_disables_implicit_env_proxy(monkeypatch):
    """บั๊ก #58: client ต้องไม่สืบทอด proxy จาก env/registry — trust_env=False เสมอ."""
    captured: dict = {}
    _spy_async_client(monkeypatch, captured)
    client = http_client(5)
    assert captured.get("trust_env") is False
    assert "proxy" not in captured  # ช่องว่าง = direct ไม่มี proxy mount
    assert client.trust_env is False
    assert captured.get("verify") is True  # strict TLS เป็น default เสมอ


def test_http_client_explicit_proxy_still_passed(monkeypatch):
    """บั๊ก #35 คงเดิม: กรอก Proxy แล้วต้องส่งต่อ httpx + ยังไม่สืบทอด env อื่น."""
    import certifi

    captured: dict = {}
    _spy_async_client(monkeypatch, captured)
    http_client(5, ca_bundle_path=certifi.where(), proxy_url="http://p.test:8080")
    assert captured.get("trust_env") is False
    assert captured.get("proxy") == "http://p.test:8080"
    assert captured.get("verify") == certifi.where()


def _fake_winreg(monkeypatch, *, enable, server):
    fake = types.ModuleType("winreg")
    fake.HKEY_CURRENT_USER = object()

    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    fake.OpenKey = lambda *a, **k: _Key()

    def query_value_ex(key, name):
        if name == "ProxyEnable":
            return (enable, 4)  # REG_DWORD
        return (server, 1)      # REG_SZ

    fake.QueryValueEx = query_value_ex
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr(sys, "platform", "win32", raising=False)


def test_detect_system_proxy_enabled_adds_scheme(monkeypatch):
    """บั๊ก #58: ProxyEnable=1 → คืน proxy URL (เติม http:// เมื่อไม่มี scheme)."""
    _fake_winreg(monkeypatch, enable=1, server="proxy.corp:8080")
    assert detect_system_proxy() == "http://proxy.corp:8080"


def test_detect_system_proxy_enabled_with_scheme(monkeypatch):
    _fake_winreg(monkeypatch, enable=1, server="http://proxy.corp:8080")
    assert detect_system_proxy() == "http://proxy.corp:8080"


def test_detect_system_proxy_disabled(monkeypatch):
    """ProxyEnable=0 → '' (ไม่ต้อง hint)."""
    _fake_winreg(monkeypatch, enable=0, server="proxy.corp:8080")
    assert detect_system_proxy() == ""


def test_detect_system_proxy_missing_values(monkeypatch):
    """ไม่มี ProxyServer → '' ไม่ exception."""
    _fake_winreg(monkeypatch, enable=1, server="")
    assert detect_system_proxy() == ""


def test_detect_system_proxy_non_windows(monkeypatch):
    """platform อื่น → '' ทันที (ไม่แตะ winreg)."""
    monkeypatch.setattr(sys, "platform", "linux", raising=False)
    assert detect_system_proxy() == ""


@pytest.mark.parametrize("bad", ["ProxyEnable"])
def test_detect_system_proxy_registry_error(monkeypatch, bad):
    """winreg error → '' (diagnostic hint ต้องไม่ทำให้ Test Connection ล้ม)."""
    _fake_winreg(monkeypatch, enable=1, server="x")

    def boom(*a, **k):
        raise OSError("no registry")

    fake = sys.modules["winreg"]
    fake.QueryValueEx = boom
    assert detect_system_proxy() == ""
