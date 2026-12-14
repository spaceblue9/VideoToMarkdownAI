"""OpenRouter provider tests — cloud opt-in guard, endpoint handling, auth header."""
from __future__ import annotations

import asyncio

import pytest
import respx

from app.core.config import ProviderConfig
from app.core.errors import ProviderAuthError, ProviderConfigError
from app.providers.openrouter import OpenRouterProvider


def make_cfg(**kw):
    base = dict(
        provider_id="openrouter",
        base_url="",
        model_id="openai/gpt-4o",
        timeout_seconds=5,
        max_retries=0,
        cloud_opt_in=True,
    )
    base.update(kw)
    return ProviderConfig(**base)


@pytest.fixture(autouse=True)
def _no_key(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")


def test_requires_explicit_cloud_optin():
    cfg = make_cfg(cloud_opt_in=False)
    with pytest.raises(ProviderConfigError):
        OpenRouterProvider(cfg)


def test_default_base_url_is_openrouter():
    p = OpenRouterProvider(make_cfg())
    assert p.config.base_url == "https://openrouter.ai"


def test_custom_base_url_honored():
    p = OpenRouterProvider(make_cfg(base_url="https://gw.corp.test/llm"))
    assert p.config.base_url == "https://gw.corp.test/llm"


def test_list_models_uses_base_url():
    with respx.mock:
        route = respx.get("https://gw.corp.test/llm/api/v1/models").respond(
            200, json={"data": [{"id": "openai/gpt-4o"}]}
        )
        p = OpenRouterProvider(make_cfg(base_url="https://gw.corp.test/llm"))
        models = asyncio.run(p.list_models())
        assert models == ["openai/gpt-4o"]
        assert route.called


def test_generate_sends_bearer_header(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "OR-KEY")
    with respx.mock:
        route = respx.post("https://openrouter.ai/api/v1/chat/completions").respond(
            200, json={"choices": [{"message": {"content": "ok"}}]}
        )
        p = OpenRouterProvider(make_cfg())
        out = asyncio.run(p.generate("", [{"role": "user", "content": "hi"}]))
        assert out == "ok"
        assert route.calls[0].request.headers.get("authorization") == "Bearer OR-KEY"


def test_auth_error_raised():
    with respx.mock:
        respx.get("https://openrouter.ai/api/v1/models").respond(401)
        p = OpenRouterProvider(make_cfg())
        with pytest.raises(ProviderAuthError):
            asyncio.run(p.list_models())


def test_proxy_url_passed_to_http_client(monkeypatch):
    """บั๊ก #35 (พบจริง 2026-12-14): เครือข่ายองค์กรบังคับผ่าน proxy — PowerShell
    (Schannel/IE settings) ใช้ได้ แต่ Python httpx direct โดน RST (WinError 10054)
    → provider ต้องส่ง config.proxy_url เข้า http_client เสมอ ( พิสูจน์ด้วย spy)"""
    calls = []

    def spy(timeout, ca_bundle_path="", proxy_url=""):
        calls.append((timeout, ca_bundle_path, proxy_url))
        return object()  # ไม่สร้าง client จริง — แค่ตรวจว่าส่งพารามิเตอร์ครบ

    monkeypatch.setattr("app.providers.openrouter.http_client", spy)
    p = OpenRouterProvider(make_cfg(proxy_url="http://muproxy-basic.mahidol:8080"))
    p._client_factory()
    assert calls == [(5, "", "http://muproxy-basic.mahidol:8080")]


def test_no_proxy_keeps_direct(monkeypatch):
    """บั๊ก #35: ไม่กรอก proxy = direct (ไม่ส่งอะไรเปลี่ยนพฤติกรรมเดิม)"""
    calls = []

    def spy(timeout, ca_bundle_path="", proxy_url=""):
        calls.append(proxy_url)
        return object()

    monkeypatch.setattr("app.providers.openrouter.http_client", spy)
    p = OpenRouterProvider(make_cfg())
    p._client_factory()
    assert calls == [""]
