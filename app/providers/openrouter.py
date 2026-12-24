"""OpenRouter provider — cloud opt-in only (explicit approval + cost warning)."""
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
from .base import http_client, translate_http_error, with_retry


class OpenRouterProvider:
    id = "openrouter"
    remote_processing = True

    def __init__(self, config: ProviderConfig, client_factory=None):
        if not config.cloud_opt_in:
            raise ProviderConfigError(
                "OpenRouter เป็น cloud provider — ต้อง opt-in อย่างชัดเจน (cost/privacy warning)"
            )
        if not config.base_url:
            # default endpoint; explicit base_url still honored (gateway/proxy override)
            config.base_url = "https://openrouter.ai"
        config.validate_for_use()
        self.config = config
        self._client_factory = client_factory or (
            lambda: http_client(config.timeout_seconds, config.ca_bundle_path,
                                config.proxy_url)
        )
        self._headers = {"Content-Type": "application/json"}
        from ..storage import secrets

        key = secrets.get_api_key(self.id)
        if key:
            self._headers["Authorization"] = f"Bearer {key}"

    async def health_check(self) -> bool:
        try:
            async with self._client_factory() as client:
                r = await client.get(f"{self.config.base_url.rstrip('/')}/api/v1/models")
                return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.get(f"{self.config.base_url.rstrip('/')}/api/v1/models")
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"GET /api/v1/models -> HTTP {r.status_code}")
            data = r.json()
            items = data.get("data", []) if isinstance(data, dict) else data
            return [m["id"] for m in items if isinstance(m, dict) and m.get("id")]

        return await with_retry(call, max_retries=self.config.max_retries)

    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
        from ..licensing import require_active

        require_active()
        payload = {
            "model": model or self.config.model_id,
            "messages": messages,
            "stream": False,
            "temperature": temperature,
        }

        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.post(
                        f"{self.config.base_url.rstrip('/')}/api/v1/chat/completions",
                        json=payload,
                        headers=self._headers,
                    )
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"POST chat -> HTTP {r.status_code}: {r.text[:200]}")
            try:
                content = r.json()["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as e:
                raise ResponseFormatError(f"รูปแบบคำตอบผิดปกติ: {e}") from e
            if not content.strip():
                raise ResponseFormatError("คำตอบว่าง")
            return content

        return await with_retry(call, max_retries=self.config.max_retries)
