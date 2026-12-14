"""Provider interface + shared HTTP logic (retry/backoff, TLS, errors)."""
from __future__ import annotations

import asyncio
import json
import random
import re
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
    return httpx.AsyncClient(timeout=timeout, verify=verify,
                             follow_redirects=False, **kwargs)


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
