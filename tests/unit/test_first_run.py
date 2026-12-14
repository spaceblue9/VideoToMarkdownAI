"""T503: first-run wizard logic tests (Qt layer kept thin, logic tested here)."""
from __future__ import annotations

import json

from app.core.config import AppConfig, ProviderConfig
from app.ui.first_run import WizardResult, is_first_run, provider_choices


def test_is_first_run_true_when_no_config(tmp_path, monkeypatch):
    monkeypatch.setattr(AppConfig, "config_path",
                        property(lambda self: tmp_path / "config.json"))
    assert is_first_run() is True


def test_is_first_run_false_when_config_exists(tmp_path, monkeypatch):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setattr(AppConfig, "config_path", property(lambda self: p))
    assert is_first_run() is False


def test_apply_sets_all_fields():
    cfg = AppConfig()
    res = WizardResult(
        output_dir=r"D:\out",
        stt_model="medium",
        provider=ProviderConfig(provider_id="openwebui", base_url="https://x",
                                model_id="m1", ca_bundle_path=r"C:\certs\ca.pem"),
    )
    res.apply(cfg)
    assert cfg.output_dir == r"D:\out"
    assert cfg.stt_model == "medium"
    assert cfg.provider.provider_id == "openwebui"
    assert cfg.provider.model_id == "m1"
    assert cfg.provider.ca_bundle_path == r"C:\certs\ca.pem"  # CA ติดมากับ provider (#23)


def test_apply_keeps_defaults_when_blank():
    cfg = AppConfig()
    orig_model = cfg.stt_model
    # truly empty provider (provider_id="") is not applied
    WizardResult(output_dir="", stt_model="", provider=ProviderConfig(provider_id="")).apply(cfg)
    assert cfg.output_dir == ""
    assert cfg.stt_model == orig_model  # untouched
    assert cfg.provider.provider_id == "openwebui"  # default kept (never overwritten)


def test_apply_roundtrip_via_save_load(tmp_path, monkeypatch):
    cfg = AppConfig()
    monkeypatch.setattr(AppConfig, "config_path",
                        property(lambda self: tmp_path / "config.json"))
    res = WizardResult(output_dir=str(tmp_path / "out"), stt_model="small",
                       provider=ProviderConfig(provider_id="ollama",
                                               base_url="http://127.0.0.1:11434",
                                               model_id="qwen3",
                                               allow_insecure_http=True))
    res.apply(cfg)
    cfg.save()
    loaded = AppConfig.load()
    assert loaded.output_dir == str(tmp_path / "out")
    assert loaded.provider.provider_id == "ollama"
    assert loaded.provider.model_id == "qwen3"


def test_provider_choices_nonempty_and_no_mock():
    ids = [pid for pid, _ in provider_choices()]
    assert ids, "wizard must offer providers"
    assert "mock" not in ids  # mock is CLI-only opt-in, never in GUI/wizard


def test_run_wizard_rejected_path_does_not_crash(tmp_path, monkeypatch):
    """Regression #22 (manual check 2026-12-14): user กด Finish แล้ว crash
    "'Wizard' object has no attribute 'Accepted'" — PySide6 >= 6.12 ตัด
    inherited enum access ผ่าน instance. ต้องใช้ scoped enum แทน."""
    from app.ui import first_run

    monkeypatch.setattr(AppConfig, "config_path",
                        property(lambda self: tmp_path / "nested" / "config.json"))
    monkeypatch.setattr(first_run, "build_wizard", lambda parent: _FakeWizard(0))  # Rejected
    from PySide6 import QtWidgets

    monkeypatch.setattr(QtWidgets.QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr("app.storage.secrets.set_api_key", lambda *a, **k: None)

    # Rejected (Qt enum = 0): ไม่ crash, ไม่เก็บ result (สร้าง default config แทน)
    assert first_run.run_first_run_wizard() is False

    # Accepted (Qt enum = 1): ไม่มี attribute 'Accepted' บน instance — ต้องไม่ AttributeError
    (tmp_path / "nested" / "config.json").unlink()  # reset first-run สำหรับรอบที่ 2
    monkeypatch.setattr(first_run, "build_wizard", lambda parent: _FakeWizard(1))
    assert first_run.run_first_run_wizard() is True
    assert (tmp_path / "nested" / "config.json").exists()  #โฟลเดอร์ nested ถูกสร้างเอง (#23)


class _FakeWizard:
    """Minimal QDialog-like double: exec() -> fixed result; ไม่มี attribute 'Accepted'."""

    def __init__(self, result: int):
        self._result = result

    def exec(self):  # noqa: A003 — mimic Qt method name
        return self._result

    def wizard_result(self):
        from app.ui.first_run import WizardResult

        # ทุก field ว่าง — apply() จะไม่ทับค่าใด (โฟกัสแค่ path ไม่ crash)
        return WizardResult(output_dir="", stt_model="",
                            provider=_Provider())


class _Provider:
    provider_id = ""
    base_url = ""
    model_id = ""
