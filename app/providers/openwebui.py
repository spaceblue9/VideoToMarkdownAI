"""Open WebUI provider (priority P0).

Endpoints ตามการ deploy ทั่วไป: GET {prefix}/api/models, POST {prefix}/api/chat/completions
ต้อง verify กับ Open WebUI version ที่ deploy จริง (gate AC-08..AC-10)
API key มาจาก credential vault เท่านั้น — ไม่อยู่ใน config/args
"""
from __future__ import annotations

import httpx

from ..core.config import ProviderConfig
from ..core.errors import (
    ProviderAuthError,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderServerError,
    ResponseFormatError,
)
from ..storage import secrets
from .base import http_client, translate_http_error, with_retry


class OpenWebUIProvider:
    id = "openwebui"
    remote_processing = True  # อาจ proxy ไป cloud LLM — ต้อง confirm กับ admin

    def __init__(self, config: ProviderConfig, client_factory=None):
        config.validate_for_use()
        if config.provider_id != self.id:
            raise ProviderConfigError(f"expect provider_id={self.id}, got {config.provider_id}")
        self.config = config
        self._client_factory = client_factory or (
            lambda: http_client(config.timeout_seconds, config.ca_bundle_path,
                                config.proxy_url)
        )
        self._headers = {"Content-Type": "application/json"}
        key = secrets.get_api_key(self.id)
        if key:
            self._headers["Authorization"] = f"Bearer {key}"

    def _url(self, path: str) -> str:
        base = self.config.base_url.rstrip("/")
        prefix = self.config.api_prefix.strip("/")
        return f"{base}/{prefix}/{path.lstrip('/')}" if prefix else f"{base}/{path.lstrip('/')}"

    async def health_check(self) -> bool:
        try:
            async with self._client_factory() as client:
                r = await client.get(self._url("/api/models"), headers=self._headers)
                return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.get(self._url("/api/models"), headers=self._headers)
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"GET /api/models -> HTTP {r.status_code}: {r.text[:200]}")
            data = r.json()
            items = data.get("data", data) if isinstance(data, dict) else data
            ids = []
            for item in items if isinstance(items, list) else []:
                if isinstance(item, dict) and item.get("id"):
                    ids.append(str(item["id"]))
                elif isinstance(item, str):
                    ids.append(item)
            return ids

        return await with_retry(call, max_retries=self.config.max_retries)

    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
        if not model:
            model = self.config.model_id
        payload = {"model": model, "messages": messages, "stream": False, "temperature": temperature}

        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.post(self._url("/api/chat/completions"), json=payload, headers=self._headers)
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"chat completions -> HTTP {r.status_code}: {r.text[:200]}")
            try:
                data = r.json()
                content = data["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as e:
                raise ResponseFormatError(f"รูปแบบคำตอบผิดปกติ: {e}; body={r.text[:200]}") from e
            if not isinstance(content, str) or not content.strip():
                raise ResponseFormatError("คำตอบว่าง")
            return content

        return await with_retry(call, max_retries=self.config.max_retries)
