"""Provider manager — registry, selection, fallback policy.

กติกา:
- ไม่มี implicit cloud fallback (AC-10): Open WebUI ล้ม = fail, ไม่ใช่สลับไป OpenRouter
- fallback ข้าม trust boundary ต้องมี user approval อย่างชัดเจน
"""
from __future__ import annotations

from ..core.config import ProviderConfig
from ..core.errors import ProviderConfigError
from .base import AIProvider
from .lmstudio import LMStudioProvider
from .ollama import OllamaProvider
from .openrouter import OpenRouterProvider
from .openwebui import OpenWebUIProvider

_REGISTRY = {
    OpenWebUIProvider.id: OpenWebUIProvider,
    OllamaProvider.id: OllamaProvider,
    LMStudioProvider.id: LMStudioProvider,
    OpenRouterProvider.id: OpenRouterProvider,
}


def create_provider(config: ProviderConfig, *, client_factory=None) -> AIProvider:
    cls = _REGISTRY.get(config.provider_id)
    if cls is None:
        raise ProviderConfigError(
            f"ไม่รู้จัก provider '{config.provider_id}' (รองรับ: {', '.join(sorted(_REGISTRY))})"
        )
    return cls(config, client_factory=client_factory) if client_factory else cls(config)


def known_provider_ids() -> list[str]:
    return sorted(_REGISTRY)
