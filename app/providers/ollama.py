"""Ollama local provider (native API)."""
from __future__ import annotations

import httpx

from ..core.config import ProviderConfig
from ..core.errors import ProviderConfigError, ResponseFormatError
from .base import http_client, translate_http_error, with_retry


class OllamaProvider:
    id = "ollama"
    remote_processing = False

    def __init__(self, config: ProviderConfig, client_factory=None):
        config.validate_for_use()
        self.config = config
        self._client_factory = client_factory or (
            lambda: http_client(config.timeout_seconds, config.ca_bundle_path,
                                config.proxy_url)
        )

    async def health_check(self) -> bool:
        try:
            async with self._client_factory() as client:
                r = await client.get(f"{self.config.base_url.rstrip('/')}/api/tags")
                return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.get(f"{self.config.base_url.rstrip('/')}/api/tags")
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code != 200:
                raise ProviderConfigError(f"GET /api/tags -> HTTP {r.status_code}")
            data = r.json()
            return [m["name"] for m in data.get("models", []) if m.get("name")]

        return await with_retry(call, max_retries=self.config.max_retries)

    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
        from ..licensing import require_active

        require_active()
        payload = {
            "model": model or self.config.model_id,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }

        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.post(f"{self.config.base_url.rstrip('/')}/api/chat", json=payload)
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code != 200:
                raise ProviderConfigError(f"POST /api/chat -> HTTP {r.status_code}: {r.text[:200]}")
            try:
                content = r.json()["message"]["content"]
            except (ValueError, KeyError, TypeError) as e:
                raise ResponseFormatError(f"รูปแบบคำตอบผิดปกติ: {e}") from e
            if not content.strip():
                raise ResponseFormatError("คำตอบว่าง")
            return content

        return await with_retry(call, max_retries=self.config.max_retries)
