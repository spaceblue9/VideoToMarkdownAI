"""Open WebUI provider tests using respx mocks (deterministic, no network). AC-08/09/10."""
from __future__ import annotations

import httpx
import pytest
import respx

from app.core.config import ProviderConfig
from app.core.errors import (
    ProviderAuthError,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderServerError,
    ProviderTimeout,
    ProviderUnreachable,
    ResponseFormatError,
)
from app.providers.openwebui import OpenWebUIProvider


def make_cfg(**kw):
    base = dict(
        provider_id="openwebui",
        base_url="https://owui.test",
        model_id="llama3",
        timeout_seconds=5,
        max_retries=0,
    )
    base.update(kw)
    return ProviderConfig(**base)


@pytest.fixture(autouse=True)
def _no_key(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "")


def test_health_check_ok():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        assert asyncio.run(p.health_check()) is True


# --- บั๊ก #39: health_check เดิมตอบ True ให้ HTML catch-all ของ SPA (api_prefix ผิด) ---


def test_health_check_rejects_html_catchall():
    """200 + HTML = ไม่ใช่ API จริง (เช่น api_prefix ผิด) — ต้องไม่ผ่าน."""
    with respx.mock:
        respx.get("https://owui.test/openwebui/api/models").respond(
            200, html="<html><body>Open WebUI</body></html>"
        )
        p = OpenWebUIProvider(make_cfg(api_prefix="openwebui"))
        import asyncio

        assert asyncio.run(p.health_check()) is False


def test_diagnose_ok_on_real_json():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is True
        assert detail


def test_diagnose_reports_html_catchall():
    with respx.mock:
        respx.get("https://owui.test/openwebui/api/models").respond(
            200, html="<html><body>SPA</body></html>"
        )
        p = OpenWebUIProvider(make_cfg(api_prefix="openwebui"))
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "prefix" in detail  # บอกสาเหตุ: ช่อง API prefix ต้องว่าง


def test_diagnose_reports_auth_failure():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(401)
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "401" in detail


def test_diagnose_reports_connect_error():
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError("refused")
        )
        p = OpenWebUIProvider(make_cfg(max_retries=0))
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "base_url" in detail


def test_diagnose_connect_error_ssl_points_to_ca_not_server():
    """บั๊ก #56: httpx ส่ง TLS verify failure มาเป็น ConnectError ด้วย —
    ข้อความต้องชี้ไปที่ CA bundle/ใบรับรอง ไม่ใช่ 'server ยังไม่ทำงาน'."""
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError(
                "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: "
                "unable to get local issuer certificate (_ssl.c:1028)"
            )
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "CA bundle" in detail
        assert "CERTIFICATE_VERIFY_FAILED" in detail


def test_diagnose_connect_error_network_includes_real_detail():
    """บั๊ก #56: network ล้มจริงต้องแสดงสาเหตุ (เช่น WinError) + คง hint base_url."""
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError(
                "[WinError 10061] No connection could be made because the "
                "target machine actively refused it"
            )
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "10061" in detail
        assert "base_url" in detail


def test_diagnose_logs_url_and_error_on_connect_error(caplog):
    """บั๊ก #57: ความล้มเหลวต้องทิ้งร่องรอยใน log — url + exception จริง."""
    import logging

    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED]")
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with caplog.at_level(logging.WARNING, logger="app.providers.openwebui"):
            ok, _detail = asyncio.run(p.diagnose())
        assert ok is False
        assert "https://owui.test/api/models" in caplog.text
        assert "CERTIFICATE_VERIFY_FAILED" in caplog.text


def test_diagnose_logs_ca_and_proxy_form_values(caplog):
    """บั๊ก #57: log ต้องมีค่า ca_bundle/proxy ที่ใช้จริงตอนกด (วินิจฉัยจาก log ได้)."""
    import logging

    with respx.mock:
        respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        # factory เฉพาะทาง: หลีกเลี่ยงโหลดไฟล์ CA จริง/ต่อ proxy จริงในเทสต์
        # (เป้าหมายของเทสต์คือ log ต้องสะท้อนค่าใน config — ไม่ใช่ transport)
        p = OpenWebUIProvider(
            make_cfg(ca_bundle_path="C:/certs/ca.pem", proxy_url="http://proxy.test:8080"),
            client_factory=lambda: httpx.AsyncClient(timeout=5),
        )
        import asyncio

        with caplog.at_level(logging.INFO, logger="app.providers.openwebui"):
            ok, _detail = asyncio.run(p.diagnose())
        assert ok is True
        assert "C:/certs/ca.pem" in caplog.text
        assert "http://proxy.test:8080" in caplog.text


def test_diagnose_logs_empty_ca_marker(caplog):
    """บั๊ก #57: ช่อง CA ว่างต้องเห็นชัดใน log เป็น (empty) แยกจากมีค่า."""
    import logging

    with respx.mock:
        respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with caplog.at_level(logging.INFO, logger="app.providers.openwebui"):
            asyncio.run(p.diagnose())
        assert "ca_bundle=(empty)" in caplog.text


def test_diagnose_cert_error_hints_system_proxy(monkeypatch):
    """บั๊ก #58: เครื่องมี system proxy → ข้อความ cert error ต้อง hint ช่อง Proxy."""
    monkeypatch.setattr("app.providers.openwebui.detect_system_proxy",
                        lambda: "http://corp.proxy:8080")
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError(
                "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: "
                "self-signed certificate in certificate chain"
            )
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
    assert ok is False
    assert "CA bundle" in detail          # hint เดิมจาก #56 ต้องอยู่
    assert "corp.proxy:8080" in detail    # hint ใหม่จาก #58
    assert "Proxy URL" in detail


def test_diagnose_network_error_hints_system_proxy(monkeypatch):
    """บั๊ก #58: network error (เช่น proxy ตาย) ก็มี hint เดียวกันเมื่อมี system proxy."""
    monkeypatch.setattr("app.providers.openwebui.detect_system_proxy",
                        lambda: "http://corp.proxy:8080")
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError("[WinError 10051] network unreachable")
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
    assert ok is False
    assert "base_url" in detail
    assert "corp.proxy:8080" in detail


def test_diagnose_no_system_proxy_no_extra_hint(monkeypatch):
    """บั๊ก #58: เครื่องไม่มี system proxy → ข้อความต้องเหมือนเดิม (ไม่มี hint เกิน)."""
    monkeypatch.setattr("app.providers.openwebui.detect_system_proxy", lambda: "")
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(
            side_effect=httpx.ConnectError(
                "[SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate"
            )
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        ok, detail = asyncio.run(p.diagnose())
    assert ok is False
    assert "Proxy URL" not in detail
    assert "CA bundle" in detail


def test_diagnose_log_never_leaks_api_key(caplog, monkeypatch):
    """บั๊ก #57 + security AC: log ต้องไม่มี API keyเด็ดขาด."""
    import logging

    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "SECRET-KEY-123")
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with caplog.at_level(logging.DEBUG, logger="app.providers.openwebui"):
            asyncio.run(p.diagnose())
        assert "SECRET-KEY-123" not in caplog.text


def test_list_models():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(
            200, json={"data": [{"id": "gpt-oss"}, {"id": "qwen3"}]}
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        models = asyncio.run(p.list_models())
        assert models == ["gpt-oss", "qwen3"]


def test_generate_success():
    with respx.mock:
        route = respx.post("https://owui.test/api/chat/completions").respond(
            200, json={"choices": [{"message": {"content": "สรุปทดสอบ"}}]}
        )
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        out = asyncio.run(p.generate("llama3", [{"role": "user", "content": "hi"}]))
        assert out == "สรุปทดสอบ"
        assert route.called


def test_api_prefix():
    with respx.mock:
        respx.get("https://owui.test/open-webui/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg(api_prefix="/open-webui"))
        import asyncio

        assert asyncio.run(p.health_check()) is True


def test_auth_error_401_not_retried():
    with respx.mock:
        route = respx.get("https://owui.test/api/models").respond(401)
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with pytest.raises(ProviderAuthError):
            asyncio.run(p.list_models())
        assert route.call_count == 1  # no retry on auth failure


def test_rate_limit_429_retryable():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(429)
        p = OpenWebUIProvider(make_cfg(max_retries=1))
        import asyncio

        with pytest.raises(ProviderRateLimited):
            asyncio.run(p.list_models())


def test_server_error_500():
    with respx.mock:
        respx.get("https://owui.test/api/models").respond(503)
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with pytest.raises(ProviderServerError):
            asyncio.run(p.list_models())


def test_timeout_retryable():
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(side_effect=httpx.ConnectTimeout("t"))
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with pytest.raises(ProviderTimeout):
            asyncio.run(p.list_models())


def test_unreachable_no_cloud_fallback():
    # AC-10: Open WebUI ล้ม -> ต้อง raise, ห้าม fallback เอง
    with respx.mock:
        respx.get("https://owui.test/api/models").mock(side_effect=httpx.ConnectError("down"))
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with pytest.raises(ProviderUnreachable):
            asyncio.run(p.list_models())


def test_malformed_response():
    with respx.mock:
        respx.post("https://owui.test/api/chat/completions").respond(200, json={"unexpected": 1})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        with pytest.raises(ResponseFormatError):
            asyncio.run(p.generate("llama3", [{"role": "user", "content": "x"}]))


def test_insecure_http_requires_optin():
    cfg = make_cfg(base_url="http://owui.test")
    with pytest.raises(ProviderConfigError):
        OpenWebUIProvider(cfg)
    cfg2 = make_cfg(base_url="http://owui.test", allow_insecure_http=True)
    p = OpenWebUIProvider(cfg2)  # should not raise
    assert p is not None


def test_bearer_header_sent_when_key_present(monkeypatch):
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda pid: "SECRET")
    with respx.mock:
        route = respx.get("https://owui.test/api/models").respond(200, json={"data": []})
        p = OpenWebUIProvider(make_cfg())
        import asyncio

        asyncio.run(p.health_check())
        assert route.calls[0].request.headers.get("authorization") == "Bearer SECRET"
