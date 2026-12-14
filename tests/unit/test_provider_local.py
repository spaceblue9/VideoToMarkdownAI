"""Ollama + LM Studio provider tests (T306/T307) — respx mocks, deterministic."""
from __future__ import annotations

import asyncio

import httpx
import pytest
import respx

from app.core.config import ProviderConfig
from app.core.errors import ProviderAuthError, ResponseFormatError
from app.providers.lmstudio import LMStudioProvider
from app.providers.ollama import OllamaProvider


def _cfg(pid: str, **kw):
    base = dict(
        provider_id=pid,
        base_url=f"http://127.0.0.1:{'11434' if pid == 'ollama' else '1234'}",
        model_id="test-model",
        timeout_seconds=5,
        max_retries=0,
        allow_insecure_http=True,  # localhost plain-HTTP requires explicit opt-in
    )
    base.update(kw)
    return ProviderConfig(**base)


# --- Ollama ---

def test_ollama_health_check_ok():
    with respx.mock:
        respx.get("http://127.0.0.1:11434/api/tags").respond(200, json={"models": []})
        p = OllamaProvider(_cfg("ollama"))
        assert asyncio.run(p.health_check()) is True


def test_ollama_health_check_unreachable():
    with respx.mock:
        respx.get("http://127.0.0.1:11434/api/tags").mock(side_effect=httpx.ConnectError("down"))
        p = OllamaProvider(_cfg("ollama"))
        assert asyncio.run(p.health_check()) is False


def test_ollama_list_models():
    with respx.mock:
        respx.get("http://127.0.0.1:11434/api/tags").respond(
            200, json={"models": [{"name": "qwen2.5:14b"}, {"name": "llama3"}]}
        )
        p = OllamaProvider(_cfg("ollama"))
        assert asyncio.run(p.list_models()) == ["qwen2.5:14b", "llama3"]


def test_ollama_generate_sends_native_payload():
    with respx.mock:
        route = respx.post("http://127.0.0.1:11434/api/chat").respond(
            200, json={"message": {"role": "assistant", "content": "สรุปok"}}
        )
        p = OllamaProvider(_cfg("ollama"))
        out = asyncio.run(p.generate("", [{"role": "user", "content": "hi"}], temperature=0.3))
        assert out == "สรุปok"
        body = route.calls[0].request.read()
        import json

        payload = json.loads(body)
        assert payload["model"] == "test-model"      # falls back to config model
        assert payload["stream"] is False
        assert payload["options"]["temperature"] == 0.3


def test_ollama_generate_empty_content_rejected():
    with respx.mock:
        respx.post("http://127.0.0.1:11434/api/chat").respond(
            200, json={"message": {"content": "   "}}
        )
        p = OllamaProvider(_cfg("ollama"))
        with pytest.raises(ResponseFormatError):
            asyncio.run(p.generate("", [{"role": "user", "content": "hi"}]))


# --- LM Studio ---

def test_lmstudio_health_check_ok():
    with respx.mock:
        respx.get("http://127.0.0.1:1234/v1/models").respond(200, json={"data": []})
        p = LMStudioProvider(_cfg("lmstudio"))
        assert asyncio.run(p.health_check()) is True


def test_lmstudio_list_models():
    with respx.mock:
        respx.get("http://127.0.0.1:1234/v1/models").respond(
            200, json={"data": [{"id": "qwen2.5-14b"}, {"id": "phi-4"}]}
        )
        p = LMStudioProvider(_cfg("lmstudio"))
        assert asyncio.run(p.list_models()) == ["qwen2.5-14b", "phi-4"]


def test_lmstudio_generate_openai_shape():
    with respx.mock:
        route = respx.post("http://127.0.0.1:1234/v1/chat/completions").respond(
            200, json={"choices": [{"message": {"role": "assistant", "content": "ok-th"}}]}
        )
        p = LMStudioProvider(_cfg("lmstudio"))
        out = asyncio.run(p.generate("explicit-model", [{"role": "user", "content": "hi"}]))
        assert out == "ok-th"
        import json

        payload = json.loads(route.calls[0].request.read())
        assert payload["model"] == "explicit-model"  # explicit model wins
        assert payload["stream"] is False


def test_lmstudio_auth_error_mapped():
    with respx.mock:
        respx.post("http://127.0.0.1:1234/v1/chat/completions").respond(401)
        p = LMStudioProvider(_cfg("lmstudio"))
        with pytest.raises(ProviderAuthError):
            asyncio.run(p.generate("", [{"role": "user", "content": "hi"}]))
