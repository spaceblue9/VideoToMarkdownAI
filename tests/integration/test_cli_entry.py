"""CLI entry-point wiring tests — main() argument routing with stubbed pipeline/DB.

Proves the --cli mode constructs the right provider (mock vs. configured)
without running the real STT/LLM stack.
"""
from __future__ import annotations

import json

import pytest

import app.main as m


def _write_mock_config(tmp_path, monkeypatch):
    cfg_dir = tmp_path / "appdata" / "VideoToMarkdownAI"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "config.json").write_text(
        json.dumps({"provider": {"provider_id": "mock", "model_id": "mock-model"}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))


class _FakeResult:
    def __init__(self, out):
        self.output_md = out


def test_cli_mock_provider_mode_constructs_mock_provider(tmp_path, monkeypatch, sample_video):
    """Regression: --cli with provider_id=mock must build MockProvider, not None
    (None made the pipeline fail with E_PROVIDER_CONFIG)."""
    from app.providers.mock import MockProvider

    _write_mock_config(tmp_path, monkeypatch)
    captured: dict = {}

    def fake_run_pipeline(**kw):
        captured.update(kw)
        return _FakeResult(tmp_path / "out.md")

    monkeypatch.setattr("app.core.pipeline.run_pipeline", fake_run_pipeline)
    monkeypatch.setattr("app.storage.db.Database", lambda *a, **k: object())

    rc = m.main(["--cli", str(sample_video), "--output-dir", str(tmp_path / "out")])
    assert rc == 0
    assert isinstance(captured.get("provider"), MockProvider)
    assert captured.get("video_path") == str(sample_video)


def test_cli_unknown_provider_fails_with_clear_error(tmp_path, monkeypatch):
    """A provider_id outside the registry must fail cleanly (no silent fallback)."""
    from app.core.errors import ProviderConfigError
    from app.providers.manager import create_provider

    with pytest.raises(ProviderConfigError):
        create_provider(_cfg_with_provider("nonexistent"))


def _cfg_with_provider(pid: str):
    from app.core.config import ProviderConfig

    return ProviderConfig(provider_id=pid, base_url="https://x.test", model_id="m")


def test_register_protocol_cli_routes(tmp_path, monkeypatch, capsys):
    calls: list[str] = []
    monkeypatch.setattr(
        "app.player.installer_registration.register",
        lambda **k: calls.append("register") or {"command": "videomd"},
    )
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    rc = m.main(["--register-protocol"])
    assert rc == 0
    assert calls == ["register"]
    assert "registered" in capsys.readouterr().out
