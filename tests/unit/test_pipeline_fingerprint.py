"""T304: config fingerprint must invalidate when template content changes (and core inputs)."""
from __future__ import annotations

from app.core.config import AppConfig, ProviderConfig
from app.core.pipeline import config_fingerprint


def _cfg(provider_id: str = "openwebui") -> AppConfig:
    return AppConfig(provider=ProviderConfig(
        provider_id=provider_id, base_url="https://x", model_id="m"))


def _tpl(tmp_path, content: str = "# v1"):
    p = tmp_path / "t.md.j2"
    p.write_text(content, encoding="utf-8")
    return p


def test_fingerprint_stable_for_same_config(tmp_path):
    tpl = _tpl(tmp_path)
    cfg = _cfg()
    assert config_fingerprint(cfg, "small", template_path=tpl) == \
        config_fingerprint(cfg, "small", template_path=tpl)


def test_fingerprint_changes_with_template_content(tmp_path):
    """Regression (T304 remaining): template edit previously did NOT change fingerprint."""
    tpl = _tpl(tmp_path, "# v1")
    cfg = _cfg()
    f1 = config_fingerprint(cfg, "small", template_path=tpl)
    tpl.write_text("# v2 edited", encoding="utf-8")
    f2 = config_fingerprint(cfg, "small", template_path=tpl)
    assert f1 != f2


def test_fingerprint_missing_template_is_stable(tmp_path):
    cfg = _cfg()
    missing = tmp_path / "nope.md.j2"
    assert config_fingerprint(cfg, "small", template_path=missing) == \
        config_fingerprint(cfg, "small", template_path=missing)


def test_fingerprint_changes_with_provider_and_stt(tmp_path):
    tpl = _tpl(tmp_path)
    base = config_fingerprint(_cfg(), "small", template_path=tpl)
    assert config_fingerprint(_cfg("ollama"), "small", template_path=tpl) != base
    assert config_fingerprint(_cfg(), "medium", template_path=tpl) != base


def test_default_template_fingerprint_deterministic(tmp_path):
    """No template_path -> hashes the real repo template; must not crash and must be stable."""
    cfg = _cfg()
    f1 = config_fingerprint(cfg, "small")
    f2 = config_fingerprint(cfg, "small")
    assert f1 == f2 and len(f1) == 16
