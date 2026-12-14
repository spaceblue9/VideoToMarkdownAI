"""T309: settings export/import — round-trip, secret rejection, validation."""
from __future__ import annotations

import json

import pytest

from app.core.config import AppConfig, ProviderConfig
from app.core.config_transfer import (
    SETTINGS_FORMAT,
    SettingsTransferError,
    export_settings,
    import_settings,
)


def make_cfg(**over) -> AppConfig:
    base = dict(
        output_dir=r"D:\out",
        stt_model="small",
        provider=ProviderConfig(
            provider_id="openwebui",
            base_url="https://owui.example",
            model_id="test-model",
            ca_bundle_path="",
        ),
    )
    base.update(over)
    return AppConfig(**base)


def test_roundtrip_export_import_equal(tmp_path):
    src = make_cfg()
    p = export_settings(src, tmp_path / "s.json")
    got, warnings = import_settings(p)
    assert got.provider == src.provider
    assert got.output_dir == src.output_dir
    assert got.stt_model == src.stt_model
    # API-key reminder always present
    assert any("API key" in w for w in warnings)


def test_export_file_has_no_secret_looking_fields(tmp_path):
    src = make_cfg()
    p = export_settings(src, tmp_path / "s.json")
    text = p.read_text(encoding="utf-8").lower()
    for marker in ("api_key", "apikey", "password", "secret", "token"):
        assert marker not in text


def test_export_atomic_no_tmp_left(tmp_path):
    p = export_settings(make_cfg(), tmp_path / "s.json")
    assert p.exists()
    assert not (tmp_path / "s.json.tmp").exists()


def test_import_rejects_wrong_format(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"format": "other-app", "schema_version": 1, "config": {}}),
                   encoding="utf-8")
    with pytest.raises(SettingsTransferError) as ei:
        import_settings(bad)
    assert ei.value.code == "E_SETTINGS_IMPORT"


def test_import_rejects_unknown_schema_version(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"format": SETTINGS_FORMAT, "schema_version": 99,
                               "config": {}}), encoding="utf-8")
    with pytest.raises(SettingsTransferError):
        import_settings(bad)


def test_import_rejects_malformed_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(SettingsTransferError):
        import_settings(bad)


def test_import_rejects_unknown_provider(tmp_path):
    bad = tmp_path / "bad.json"
    payload = {"format": SETTINGS_FORMAT, "schema_version": 1,
               "config": {"provider": {"provider_id": "skynet", "base_url": "https://x",
                                       "model_id": "m"}}}
    bad.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SettingsTransferError):
        import_settings(bad)


def test_import_rejects_secret_looking_key(tmp_path):
    """Even inside an otherwise-valid export, any secret-like key is refused."""
    bad = tmp_path / "bad.json"
    payload = {"format": SETTINGS_FORMAT, "schema_version": 1,
               "config": {"provider": {"provider_id": "openwebui",
                                       "base_url": "https://owui.example",
                                       "model_id": "m"},
                          "api_key": "sk-should-not-be-here"}}
    bad.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(SettingsTransferError) as ei:
        import_settings(bad)
    assert "secret" in str(ei.value).lower() or "api_key" in str(ei.value)


def test_import_openrouter_without_optin_fails(tmp_path):
    p = tmp_path / "s.json"
    cfg = make_cfg(provider=ProviderConfig(
        provider_id="openrouter", base_url="https://openrouter.ai/api/v1",
        model_id="m", cloud_opt_in=False))
    export_settings(cfg, p)
    with pytest.raises(SettingsTransferError):
        import_settings(p)


def test_import_warns_missing_ca_bundle(tmp_path):
    cfg = make_cfg(provider=ProviderConfig(
        provider_id="openwebui", base_url="https://owui.example", model_id="m",
        ca_bundle_path=str(tmp_path / "no_such_ca.pem")))
    p = export_settings(cfg, tmp_path / "s.json")
    got, warnings = import_settings(p)
    assert got.provider.ca_bundle_path.endswith("no_such_ca.pem")
    assert any("ca_bundle_path" in w for w in warnings)


def test_import_ignores_unknown_fields(tmp_path):
    """Forward-compat: extra keys in file are dropped, not fatal."""
    p = tmp_path / "s.json"
    payload = {"format": SETTINGS_FORMAT, "schema_version": 1,
               "config": {"output_dir": str(tmp_path), "future_field": 42,
                          "provider": {"provider_id": "ollama",
                                       "base_url": "http://127.0.0.1:11434",
                                       "model_id": "llama3",
                                       "allow_insecure_http": True}}}
    p.write_text(json.dumps(payload), encoding="utf-8")
    got, _ = import_settings(p)
    assert got.provider.provider_id == "ollama"
