"""LM Studio provider (OpenAI-compatible /v1)."""
from __future__ import annotations

import httpx

from ..core.config import ProviderConfig
from ..core.errors import ProviderAuthError, ProviderConfigError, ResponseFormatError
from .base import http_client, translate_http_error, with_retry


class LMStudioProvider:
    id = "lmstudio"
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
                r = await client.get(f"{self.config.base_url.rstrip('/')}/v1/models")
                return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.get(f"{self.config.base_url.rstrip('/')}/v1/models")
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code != 200:
                raise ProviderConfigError(f"GET /v1/models -> HTTP {r.status_code}")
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
                        f"{self.config.base_url.rstrip('/')}/v1/chat/completions", json=payload
                    )
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"POST /v1/chat/completions -> HTTP {r.status_code}")
            try:
                content = r.json()["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as e:
                raise ResponseFormatError(f"รูปแบบคำตอบผิดปกติ: {e}") from e
            if not content.strip():
                raise ResponseFormatError("คำตอบว่าง")
            return content

        return await with_retry(call, max_retries=self.config.max_retries)
