"""Synthetic-key licensing contract, persistence, gates and Windows integration."""
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app import licensing as lic
from scripts.license_owner import generate_keys, load_private, prepare_claims, sign_claims

NOW = 1_800_000_000_000


@pytest.fixture
def keys():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return private, public


@pytest.fixture
def licensed(tmp_path, keys):
    private, public = keys
    service = lic.LicenseService(tmp_path / "license.json", public, clock=lambda: NOW)
    yield service, private, public
    service.path.unlink(missing_ok=True)


def issue(private, public, request, *, now=NOW, previous="", customer="customer-001"):
    return sign_claims(private, prepare_claims(customer, request, public, previous, now))


def test_native_dpapi_request_activate_and_reload(licensed):
    service, private, public = licensed
    assert service.status().mode == "locked"
    request = service.request_code()
    assert request == service.request_code()
    token = issue(private, public, request)
    assert service.activate(token).mode == "active"
    restored = lic.LicenseService(service.path, public, clock=lambda: NOW)
    assert restored.status().mode == "active"
    assert request.split(".")[1] not in service.path.read_text()
    assert token not in service.path.read_text()
    service.clock = lambda: NOW + lic.YEAR_MS
    assert service.status().mode == "expired"


@pytest.mark.parametrize("case", ["wrong-device", "wrong-product", "wrong-key", "term", "future", "corrupt"])
def test_invalid_license_never_active(keys, case):
    private, public = keys
    device = "a" * 64
    claims = prepare_claims("customer-001", "VMD1." + device, public, now=NOW)
    if case == "wrong-device":
        claims["device"] = "b" * 64
    elif case == "wrong-product":
        claims["product"] = "project-blueprint"
    elif case == "term":
        claims["expiresAt"] += 1
    elif case == "future":
        claims["issuedAt"] += 600_000
        claims["startsAt"] += 600_000
        claims["expiresAt"] += 600_000
    elif case == "wrong-key":
        private = Ed25519PrivateKey.generate()
    token = issue(private, public, "VMD1." + device) if case == "wrong-key" else sign_claims(private, claims)
    if case == "corrupt":
        token = "VML1.invalid.invalid"
    assert lic.verify_license(token, device, public, NOW).mode == "locked"


def test_renewal_preserves_remaining_days_and_checks_customer(keys):
    private, public = keys
    request = "VMD1." + "a" * 64
    old = issue(private, public, request)
    renewed = lic.read_claims(issue(private, public, request, now=NOW + 1000, previous=old), public)
    assert renewed["expiresAt"] == NOW + 2 * lic.YEAR_MS
    renewed_expired = lic.read_claims(issue(private, public, request, now=NOW + 2 * lic.YEAR_MS, previous=old), public)
    assert renewed_expired["expiresAt"] == NOW + 3 * lic.YEAR_MS
    with pytest.raises(ValueError):
        issue(private, public, request, previous=old, customer="other-customer")


def test_storage_cannot_move_to_another_profile(licensed, tmp_path):
    service, private, public = licensed
    token = issue(private, public, service.request_code())
    service.activate(token)
    other = tmp_path / "other-profile" / "license.json"
    other.parent.mkdir()
    other.write_bytes(service.path.read_bytes())
    assert lic.LicenseService(other, public, clock=lambda: NOW).status().mode == "locked"


def test_corrupt_storage_not_replaced_and_no_shortening(licensed):
    service, private, public = licensed
    request = service.request_code()
    token = issue(private, public, request)
    renewed = issue(private, public, request, now=NOW + 1000, previous=token)
    service.activate(renewed)
    original = service.path.read_bytes()
    with pytest.raises(lic.LicenseError):
        service.activate(token)
    assert service.path.read_bytes() == original
    service.path.write_text("invalid")
    assert service.status().mode == "locked"
    with pytest.raises(lic.LicenseError):
        service.request_code()
    assert service.path.read_text() == "invalid"


def test_frozen_missing_bootstrap_is_locked(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(lic, "_mode", None)
    monkeypatch.setattr(lic, "_public_key", b"")
    assert lic.service().status().mode == "locked"
    with pytest.raises(lic.LicenseError):
        lic.require_active()


def test_customer_entry_contains_only_public_key(keys, tmp_path):
    from scripts.license_build_entry import generate

    _, public = keys
    pem = tmp_path / "public.pem"
    pem.write_bytes(public)
    target = tmp_path / "entry.py"
    generate(Path("entry_videomd.py"), target, pem)
    text = target.read_text()
    assert "configure('customer'" in text and "PUBLIC KEY" in text
    assert "PRIVATE KEY" not in text
    pem.write_bytes(b"not a public key")
    with pytest.raises(ValueError):
        generate(Path("entry_videomd.py"), target, pem)


def test_owner_encrypted_keys_outside_repo_only(tmp_path):
    password = "synthetic-test-password"
    try:
        private_file, public_file = generate_keys(tmp_path, password)
        private = load_private(private_file, password)
        assert isinstance(private, Ed25519PrivateKey)
        assert b"ENCRYPTED PRIVATE KEY" in private_file.read_bytes()
        with pytest.raises(ValueError):
            generate_keys(tmp_path, password)
        with pytest.raises(ValueError):
            generate_keys(Path.cwd(), password)
    finally:
        for name in ("private.pem", "public.pem"):
            (tmp_path / name).unlink(missing_ok=True)


def test_owner_dpapi_key_roundtrip(tmp_path):
    try:
        path, _ = generate_keys(tmp_path)
        assert isinstance(load_private(path), Ed25519PrivateKey)
        assert b"PRIVATE KEY" not in path.read_bytes()
    finally:
        for name in ("owner-key.dpapi", "public.pem"):
            (tmp_path / name).unlink(missing_ok=True)


def test_locked_pipeline_and_cli_have_no_job_or_provider_effects(monkeypatch, cfg, db, tmp_path):
    from app.core.pipeline import run_pipeline
    from app.main import main

    monkeypatch.setattr(lic, "service", lambda: lic.LicenseService(tmp_path / "locked.json"))
    with pytest.raises(lic.LicenseError):
        run_pipeline(video_path=tmp_path / "does-not-exist.mp4", cfg=cfg, db=db)
    assert not db.query("SELECT * FROM jobs")
    assert main(["--cli", str(tmp_path / "does-not-exist.mp4")]) == 1


def test_expired_gui_keeps_reading_and_blocks_record_before_clearing(qtbot, cfg, monkeypatch):
    from app.ui.main_window import MainWindow

    fake = type("Expired", (), {"status": lambda self: lic.LicenseStatus("expired", "หมดอายุ")})()
    monkeypatch.setattr(lic, "service", lambda: fake)
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    monkeypatch.setattr("PySide6.QtWidgets.QMessageBox.information", staticmethod(lambda *a: None))
    window = MainWindow(cfg)
    qtbot.addWidget(window)
    window.preview_page.editor.setPlainText("เอกสารเดิม")
    assert window.preview_page.editor.isReadOnly()
    window.record_page.transcript.setPlainText("บันทึกเดิม")
    window.record_page.start_recording()
    assert window.record_page.transcript.toPlainText() == "บันทึกเดิม"
    assert window.record_page._thread is None
    window.queue_page._timer.stop()


def test_license_cli_activation_report_and_no_overwrite(licensed, monkeypatch, tmp_path):
    import json

    from app.main import main

    service, private, public = licensed
    monkeypatch.setattr(lic, "service", lambda: service)
    report = tmp_path / "request.json"
    assert main(["--license-request", "--license-report", str(report)]) == 0
    request = json.loads(report.read_text())["request"]
    token_file = tmp_path / "activation.txt"
    token_file.write_text(issue(private, public, request), encoding="utf-8")
    try:
        activated = tmp_path / "activated.json"
        assert main(["--license-activate-file", str(token_file), "--license-report", str(activated)]) == 0
        assert json.loads(activated.read_text())["mode"] == "active"
        original = report.read_bytes()
        assert main(["--license-status", "--license-report", str(report)]) == 1
        assert report.read_bytes() == original
    finally:
        token_file.unlink()


def test_customer_activation_dialog(qtbot, licensed, monkeypatch):
    from app.ui.license_dialog import LicenseDialog

    service, private, public = licensed
    monkeypatch.setattr("app.ui.license_dialog.service", lambda: service)
    monkeypatch.setattr("PySide6.QtWidgets.QMessageBox.information", staticmethod(lambda *a: None))
    dialog = LicenseDialog()
    qtbot.addWidget(dialog)
    assert not dialog.request_button.isHidden() and dialog.request_button.isEnabled()
    assert not dialog.activate_button.isHidden()
    dialog.copy_request()
    dialog.token.setPlainText(issue(private, public, dialog.request.text()))
    dialog.activate()
    assert "customer-001" in dialog.status_label.text()
    assert not dialog.token.toPlainText()
    assert service.status().active
    from PySide6.QtWidgets import QApplication

    QApplication.clipboard().clear()


@pytest.mark.parametrize("development", [True, False])
def test_non_customer_dialog_has_no_unusable_activation_actions(qtbot, monkeypatch, tmp_path, development):
    from app.ui.license_dialog import LicenseDialog

    service = lic.LicenseService(tmp_path / "license.json", development=development)
    monkeypatch.setattr("app.ui.license_dialog.service", lambda: service)
    monkeypatch.setattr(service, "request_code", lambda: pytest.fail("must not request in a non-customer build"))
    monkeypatch.setattr(service, "activate", lambda *_: pytest.fail("must not activate in a non-customer build"))
    monkeypatch.setattr("PySide6.QtWidgets.QMessageBox.warning", lambda *_: pytest.fail("no misleading warning"))
    monkeypatch.setattr("PySide6.QtWidgets.QApplication.clipboard", lambda: pytest.fail("clipboard must stay unchanged"))
    dialog = LicenseDialog()
    qtbot.addWidget(dialog)
    for widget in (dialog.request, dialog.request_button, dialog.token, dialog.activate_button):
        assert widget.isHidden() and not widget.isEnabled()
    dialog.copy_request()
    dialog.activate()
    assert not service.path.exists()
    if development:
        assert "ไม่ต้องเปิดใช้สิทธิ์" in dialog.status_label.text()
        assert "License Manager" in dialog.help_label.text()
        assert "365" not in dialog.status_label.text()
    else:
        assert "ผู้พัฒนา" in dialog.help_label.text()


def test_owner_header_identifies_edition(qtbot, cfg, monkeypatch):
    from app.ui.main_window import MainWindow

    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    window = MainWindow(cfg)
    qtbot.addWidget(window)
    assert window.btn_license.text() == "รุ่นเจ้าของ · พร้อมใช้งาน"
    assert not window.preview_page.editor.isReadOnly()
    window.queue_page._timer.stop()


def test_locked_worker_does_not_touch_jobs(cfg, db, monkeypatch, tmp_path):
    from app.core.jobs import QueueWorker

    monkeypatch.setattr(lic, "service", lambda: lic.LicenseService(tmp_path / "locked.json"))
    monkeypatch.setattr("app.core.jobs.JobRepository", lambda *_: pytest.fail("must not touch queue"))
    worker = QueueWorker(cfg, db)
    finished = []
    worker.finished_all.connect(lambda: finished.append(True))
    worker.run()
    assert worker.wait_finished(0) and finished == [True]


@pytest.mark.asyncio
async def test_direct_provider_rejects_work_when_locked(monkeypatch, tmp_path):
    from app.providers.mock import MockProvider

    monkeypatch.setattr(lic, "service", lambda: lic.LicenseService(tmp_path / "locked.json"))
    provider = MockProvider()
    with pytest.raises(lic.LicenseError):
        await provider.generate("mock", [{"role": "user", "content": "test"}])
    assert not provider.calls


@pytest.mark.asyncio
@pytest.mark.parametrize("module_name,class_name", [
    ("openrouter", "OpenRouterProvider"), ("openwebui", "OpenWebUIProvider"),
    ("ollama", "OllamaProvider"), ("lmstudio", "LMStudioProvider"),
])
async def test_real_provider_gate_before_transport(module_name, class_name, monkeypatch, tmp_path):
    import importlib

    monkeypatch.setattr(lic, "service", lambda: lic.LicenseService(tmp_path / "locked.json"))
    cls = getattr(importlib.import_module("app.providers." + module_name), class_name)
    # Constructor configuration is independent; an uninitialised instance proves
    # generate checks the license before reading settings or touching transport.
    provider = cls.__new__(cls)
    with pytest.raises(lic.LicenseError):
        await provider.generate("synthetic", [{"role": "user", "content": "test"}])


def test_core_recorder_checks_license_before_opening_audio(monkeypatch, tmp_path):
    from app.audio.capture import Recorder

    monkeypatch.setattr(lic, "service", lambda: lic.LicenseService(tmp_path / "locked.json"))
    with pytest.raises(lic.LicenseError):
        Recorder.__new__(Recorder).run()


def test_expired_document_read_export_allowed_save_denied(qtbot, cfg, monkeypatch, tmp_path):
    from PySide6 import QtWidgets

    from app.ui.main_window import MainWindow

    monkeypatch.setattr(lic, "service", lambda: type("Expired", (), {
        "status": lambda self: lic.LicenseStatus("expired", "หมดอายุ"),
    })())
    monkeypatch.setattr("app.storage.secrets.get_api_key", lambda _: "")
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", staticmethod(lambda *a: None))
    window = MainWindow(cfg)
    qtbot.addWidget(window)
    page = window.preview_page
    original = tmp_path / "existing.md"
    original.write_text("# เอกสารเดิม", encoding="utf-8")
    page.current_path = original
    page.editor.setPlainText("# เอกสารเดิม")
    page._save()
    assert original.read_text(encoding="utf-8") == "# เอกสารเดิม"
    exported = tmp_path / "export.html"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a: (str(exported), "")))
    page._export_as()
    assert "เอกสารเดิม" in exported.read_text(encoding="utf-8")
    assert page.editor.isReadOnly()
    window.queue_page._timer.stop()
