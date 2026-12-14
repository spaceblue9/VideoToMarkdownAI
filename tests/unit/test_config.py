"""Config tests — profiles, provider validation, no secrets on disk (T003, AC-13)."""
from __future__ import annotations

import pytest

from app.core.config import AppConfig, ProviderConfig
from app.core.errors import ProviderConfigError


def test_default_config_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "ad"))
    cfg = AppConfig(output_dir=str(tmp_path / "out"))
    cfg.save()
    loaded = AppConfig.load()
    assert loaded.output_dir == str(tmp_path / "out")
    assert loaded.profile == "local"


def test_config_has_no_secret_fields():
    # structural guard: ProviderConfig must not gain token/key/password fields
    import dataclasses

    names = {f.name for f in dataclasses.fields(ProviderConfig)}
    assert not any("key" in n or "token" in n or "secret" in n or "password" in n for n in names)
    names2 = {f.name for f in dataclasses.fields(AppConfig)}
    assert not any("key" in n or "token" in n or "secret" in n or "password" in n for n in names2)


def test_env_profile_override(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "ad"))
    monkeypatch.setenv("VIDEOMD_PROFILE", "enterprise")
    cfg = AppConfig.load()
    assert cfg.profile == "enterprise"


@pytest.mark.parametrize(
    "provider_cfg",
    [
        ProviderConfig(provider_id="openwebui", base_url="", model_id="m"),          # no url
        ProviderConfig(provider_id="openwebui", base_url="https://x", model_id=""),  # no model
        ProviderConfig(provider_id="openwebui", base_url="http://x", model_id="m"),  # insecure http
        ProviderConfig(provider_id="openwebui", base_url="ftp://x", model_id="m"),   # bad scheme
    ],
)
def test_provider_validation_rejects(provider_cfg):
    with pytest.raises(ProviderConfigError):
        provider_cfg.validate_for_use()


def test_provider_validation_accepts_https_with_model():
    ProviderConfig(provider_id="openwebui", base_url="https://x", model_id="m").validate_for_use()


def test_provider_validation_allows_explicit_http():
    ProviderConfig(provider_id="ollama", base_url="http://localhost:11434",
                   model_id="llama3", allow_insecure_http=True).validate_for_use()


def test_openrouter_requires_explicit_cloud_opt_in():
    """T508 regression: no implicit cloud fallback — config-level enforcement."""
    with pytest.raises(ProviderConfigError):
        ProviderConfig(provider_id="openrouter", base_url="https://openrouter.ai/api/v1",
                       model_id="m").validate_for_use()
    # with explicit opt-in it validates
    ProviderConfig(provider_id="openrouter", base_url="https://openrouter.ai/api/v1",
                   model_id="m", cloud_opt_in=True).validate_for_use()


def test_resolved_ffmpeg_found_or_clear_error():
    cfg = AppConfig()
    ff, fp = cfg.resolved_ffmpeg()  # tools/ffmpeg provisioned in dev env
    from pathlib import Path

    assert Path(ff).exists() and Path(fp).exists()


def test_resolved_ffmpeg_missing_raises(monkeypatch):
    from app.core import config as config_mod
    from app.core.errors import FFmpegNotFound

    monkeypatch.setattr(config_mod, "_find_in_path", lambda name: "")
    monkeypatch.setattr(config_mod, "_find_in_tools", lambda probe=False: "")
    cfg = AppConfig(ffmpeg_path="/nonexistent/ffmpeg.exe", ffprobe_path="/nonexistent/ffprobe.exe")
    with pytest.raises(FFmpegNotFound):
        cfg.resolved_ffmpeg()
