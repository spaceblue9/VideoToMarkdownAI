"""Provider interface + shared HTTP logic (retry/backoff, TLS, errors)."""
from __future__ import annotations

import asyncio
import json
import random
import re
import sys
from typing import Protocol, runtime_checkable

import httpx

from ..core.errors import (
    AppError,
    ProviderAuthError,
    ProviderRateLimited,
    ProviderServerError,
    ProviderTimeout,
    ProviderUnreachable,
)


@runtime_checkable
class AIProvider(Protocol):
    """Interface contract (blueprint 7.1)."""

    id: str
    remote_processing: bool

    async def health_check(self) -> bool: ...
    async def list_models(self) -> list[str]: ...
    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str: ...


class Capability:
    """Capability metadata — don't assume every model does vision/JSON."""

    def __init__(self, supports_vision: bool = False, supports_json_output: bool = False,
                 max_context_tokens: int | None = None):
        self.supports_vision = supports_vision
        self.supports_json_output = supports_json_output
        self.max_context_tokens = max_context_tokens


def http_client(timeout: float, ca_bundle_path: str = "",
                proxy_url: str = "") -> httpx.AsyncClient:
    verify: bool | str = True  # strict TLS verification; never verify=False by default
    if ca_bundle_path:
        verify = ca_bundle_path
    kwargs = {}
    if proxy_url:
        kwargs["proxy"] = proxy_url  # httpx>=0.28 (บั๊ก #35: network บังคับ proxy)
    # บั๊ก #58: trust_env=False — httpx ค่า default (True) จะ "สืบทอด" proxy จาก
    # Windows แบบเงียบ ๆ: urllib.getproxies() = env proxies ก่อน, ถ้าไม่มีจึงอ่าน
    # WinINET registry (ProxyEnable=1) → ส่ง traffic ทุกก้อนผ่าน MITM proxy ของ
    # องค์กรได้แม้ช่อง Proxy ในฟอร์มว่างเปล่า → self-signed cert in chain (ERR19)
    # ทั้งที่ browser ใช้ได้ (browser ข้ามผ่าน ProxyOverride แต่ httpx ไม่ลิสต์นั้น)
    # เคสจริง 2026-12-18: muproxy-basic.mahidol:8080 ดัก TLS ไป 172.29.84.14
    # นโยบายแอป: ช่อง Proxy ว่าง = direct เสมอ; กรอก = ใช้ตัวนั้นเท่านั้น (explicit)
    return httpx.AsyncClient(timeout=timeout, verify=verify, trust_env=False,
                             follow_redirects=False, **kwargs)


def detect_system_proxy() -> str:
    """คืน Windows system proxy (WinINET registry) ถ้าเปิดอยู่ มิฉะนั้น "" — ใช้เพื่อ hint เท่านั้น.

    บั๊ก #58: แอปไม่ได้ใช้ proxy นี้เชื่อมต่อเอง (ดู ``http_client``) — ฟังก์ชันนี้
    มีไว้ให้ Test Connection บอกผู้ใช้เมื่อเครือข่ายบังคับ proxy แต่ช่อง Proxy ว่าง
    """
    if not sys.platform.startswith("win"):
        return ""
    try:
        import winreg
    except ImportError:  # pragma: no cover — non-Windows
        return ""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        ) as key:
            enable = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
            if enable != 1:
                return ""
            server = str(winreg.QueryValueEx(key, "ProxyServer")[0]).strip()
    except (OSError, ValueError, TypeError):
        return ""
    if not server:
        return ""
    return server if "://" in server else f"http://{server}"


def translate_http_error(exc: Exception, status: int | None = None) -> AppError:
    if isinstance(exc, httpx.TimeoutException):
        return ProviderTimeout(str(exc))
    if isinstance(exc, (httpx.ConnectError, httpx.NetworkError)):
        return ProviderUnreachable(str(exc))
    if status is not None:
        if status in (401, 403):
            return ProviderAuthError(f"HTTP {status}")
        if status == 429:
            return ProviderRateLimited(f"HTTP {status}")
        if status >= 500:
            return ProviderServerError(f"HTTP {status}")
    return ProviderUnreachable(str(exc))


async def with_retry(coro_factory, *, max_retries: int = 3, base_delay: float = 0.5):
    """Bounded exponential backoff + jitter for transient errors only."""

    async def run():
        return await coro_factory()

    attempt = 0
    while True:
        try:
            return await run()
        except AppError as e:
            if not e.retryable or attempt >= max_retries:
                raise
            delay = base_delay * (2 ** attempt) * (0.5 + random.random())
            await asyncio.sleep(delay)
            attempt += 1


JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def extract_json(text: str) -> dict:
    """Parse JSON from model output; tolerate code fences; bounded — no auto-repair beyond strip."""
    cleaned = JSON_FENCE_RE.sub("", text.strip()).strip()
    # try direct, then first {...} block
    try:
        obj = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise
        obj = json.loads(cleaned[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("model returned non-object JSON")
    return obj
