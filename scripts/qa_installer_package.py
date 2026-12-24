"""Install, upgrade and uninstall an installer in a disposable directory.

/QA=1 disables shortcuts, uninstall registry and protocol changes in the Inno
script. Real application data and existing protocol registration are checked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
import winreg
from pathlib import Path

from app.player.installer_registration import read_registration

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def uninstall_registry():
    values = {}
    for edition in ("VideoToMarkdownAI-Owner", "VideoToMarkdownAI-LicenseManager", "VideoToMarkdownAI"):
        key = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{edition}_is1"
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_READ | view) as handle:
                    values[f"{edition}-{view}"] = [winreg.EnumValue(handle, n) for n in range(winreg.QueryInfoKey(handle)[1])]
            except FileNotFoundError:
                values[f"{edition}-{view}"] = None
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--installer", type=Path, required=True)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--flavor", choices=("owner", "manager", "customer"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    output = ROOT / "output-program" / ("installer-qa-" + args.tag + "-" + args.flavor)
    output.mkdir(parents=True, exist_ok=False)
    real_profile = Path(os.environ["LOCALAPPDATA"]) / "VideoToMarkdownAI"
    original_data = {name: digest(real_profile / name) for name in ("config.json", "license.json")}
    registry_before, protocol_before = uninstall_registry(), read_registration()
    evidence = {"flavor": args.flavor}
    with tempfile.TemporaryDirectory(prefix="videomd-installer-qa-") as temporary:
        folder = Path(temporary).resolve()
        install = folder / "installed"
        profile = folder / "profile"
        env = {**os.environ, "LOCALAPPDATA": str(profile), "APPDATA": str(folder / "roaming")}
        # Synthetic data must survive both upgrade and uninstall.
        retained = [
            profile / "VideoToMarkdownAI/config.json", profile / "VideoToMarkdownAI/license.json",
            folder / "output/existing.md", folder / "owner-keys/owner-key.dpapi",
            install / "_internal/tools/models/faster-whisper-small/config.json", install / "user-note.md",
        ]
        for file in retained:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('{"synthetic":"must survive"}', encoding="utf-8")
        before = {file: digest(file) for file in retained}
        exe_name = "VideoToMarkdownAI-LicenseManager.exe" if args.flavor == "manager" else "VideoToMarkdownAI.exe"
        installed_exe = install / exe_name
        source_digest = digest(args.payload.resolve() / exe_name)
        common = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/QA=1"]

        def install_once(label):
            process = subprocess.run([str(args.installer.resolve()), *common, f"/DIR={install}",
                                      "/TASKS=", "/NOICONS", "/NOCLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS",
                                      f"/LOG={output / (label + '.log')}"], env=env, timeout=300, check=False)
            assert process.returncode == 0, (label, process.returncode)
            assert digest(installed_exe) == source_digest
            assert all(digest(file) == value for file, value in before.items())

        foreign_manifest = install / "package-info.json"
        foreign_text = json.dumps({"edition": "owner" if args.flavor == "customer" else "customer"})
        foreign_manifest.write_text(foreign_text, encoding="utf-8")
        blocked = subprocess.run([str(args.installer.resolve()), *common, f"/DIR={install}",
                                  "/TASKS=", "/NOICONS", "/NOCLOSEAPPLICATIONS",
                                  f"/LOG={output / 'foreign-edition.log'}"], env=env, timeout=60, check=False)
        assert blocked.returncode != 0
        assert not installed_exe.exists()
        assert foreign_manifest.read_text() == foreign_text
        foreign_manifest.unlink()
        evidence["different_edition"] = "blocked before copying files"
        install_once("install")
        evidence["install"] = "passed; executable hash matches payload"
        if args.flavor != "manager":
            subprocess.run([str(installed_exe), "--selftest"], env=env, timeout=45, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if args.flavor == "owner":
            report = folder / "status.json"
            subprocess.run([str(installed_exe), "--license-status", "--license-report", str(report)],
                           env=env, timeout=30, check=True)
            assert json.loads(report.read_text())["mode"] == "development"
            evidence["installed_selftest_and_owner_mode"] = "passed"
        if args.flavor == "customer":
            customer_env = {**env, "LOCALAPPDATA": str(folder / "customer-clean")}
            counter = 0

            def license_action(*options, expected_code=0):
                nonlocal counter
                counter += 1
                report = folder / f"customer-status-{counter}.json"
                result = subprocess.run([str(installed_exe), *options, "--license-report", str(report)],
                                        env=customer_env, timeout=30, check=False)
                assert result.returncode == expected_code
                return json.loads(report.read_text())

            initial = license_action("--license-status")
            assert initial["mode"] == "locked" and initial["message"] == "กรุณาเปิดใช้สิทธิ์"
            denied = subprocess.run([str(installed_exe), "--cli", str(folder / "missing.mp4")],
                                    env=customer_env, timeout=30, check=False)
            assert denied.returncode == 1
            assert not list((folder / "customer-clean").rglob("*.db"))
            request = license_action("--license-request")["request"]
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

            from app.licensing import DEVICE, PRODUCT, YEAR_MS, b64

            assert request.startswith("VMD1.") and DEVICE.fullmatch(request.split(".")[1])
            store = folder / "customer-clean/VideoToMarkdownAI/license.json"
            original_store = store.read_bytes()
            # Test wrong issuer with a fresh in-memory key; never open the
            # owner's private key or issue a real customer entitlement in QA.
            now = int(time.time() * 1000)
            claims = {"product": PRODUCT, "customer": "qa-wrong-issuer", "device": request.split(".")[1],
                      "issuedAt": now, "expiresAt": now + YEAR_MS}
            signed = "VML1." + b64(json.dumps(claims).encode())
            signature = Ed25519PrivateKey.generate().sign(signed.encode())
            token_file = folder / "wrong-issuer.txt"
            token_file.write_text(signed + "." + b64(signature), encoding="ascii")
            assert license_action("--license-activate-file", str(token_file), expected_code=1)["mode"] == "error"
            assert store.read_bytes() == original_store
            assert license_action("--license-status")["mode"] == "locked"
            token_file.unlink()
            evidence["installed_selftest_and_customer_mode"] = "passed; locked until activated"
            evidence["customer_request_and_cli_gate"] = "request created; processing denied before database creation"
            evidence["wrong_issuer_license"] = "rejected; profile unchanged and remains locked"
            evidence["real_owner_license_activation"] = "not performed; owner private key never accessed"
        installed_exe.write_bytes(b"synthetic outdated executable")
        install_once("upgrade")
        evidence["upgrade"] = "passed; old executable replaced and retained data unchanged"
        subprocess.run([str(install / "unins000.exe"), *common, f"/LOG={output / 'uninstall.log'}"],
                       env=env, timeout=90, check=True)
        deadline = time.monotonic() + 15
        while installed_exe.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not installed_exe.exists()
        assert all(digest(file) == value for file, value in before.items())
        evidence["uninstall"] = "passed; app removed; profiles, models, notes, output and owner key sentinel retained"
    assert uninstall_registry() == registry_before
    assert read_registration() == protocol_before
    assert {name: digest(real_profile / name) for name in original_data} == original_data
    evidence["real_config_license_registry_protocol"] = "unchanged"
    evidence["temporary_test_directory"] = "removed"
    (output / "result.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
