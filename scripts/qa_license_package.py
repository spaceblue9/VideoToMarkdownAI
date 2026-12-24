"""Build and exercise a customer package with ephemeral keys/profiles only.

The resulting QA package cannot be issued production licenses. Private key and
activation records are never retained. Existing packages/profiles are untouched.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.licensing import YEAR_MS, LicenseService
from scripts.license_owner import prepare_claims, sign_claims

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    # Prefix makes accidental distribution of this synthetic package conspicuous.
    if not args.tag.startswith("customer-qa-") or not all(c.isalnum() or c in "-_" for c in args.tag):
        parser.error("Use a new customer-qa-* tag")
    output = ROOT / "output-program" / args.tag
    output.mkdir(parents=True, exist_ok=False)
    if (ROOT / "dist" / args.tag).exists() or (ROOT / "build" / args.tag).exists():
        parser.error("Choose a new tag; existing builds are preserved")
    evidence = {}
    with tempfile.TemporaryDirectory(prefix="videomd-license-qa-") as temporary:
        folder = Path(temporary)
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        public_file = folder / "public.pem"
        public_file.write_bytes(public)
        env = {**os.environ, "LOCALAPPDATA": str(folder / "profile")}
        with (output / "build.log").open("w", encoding="utf-8") as log:
            subprocess.run([
                "powershell", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts/build_windows.ps1"),
                "-PythonExe", sys.executable, "-Customer", "-LicensePublicKey", str(public_file), "-BuildTag", args.tag,
            ], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
        exe = ROOT / "dist" / args.tag / "VideoToMarkdownAI" / "VideoToMarkdownAI.exe"
        (exe.parent / "QA_ONLY.txt").write_text(
            "Synthetic licensing QA package. Do not distribute to customers.\n"
            "The ephemeral signing key is discarded after QA.\n", encoding="utf-8")
        counter = 0

        def action(*options, profile=None):
            nonlocal counter
            counter += 1
            report = folder / f"report-{counter}.json"
            result = subprocess.run([str(exe), *options, "--license-report", str(report)],
                                    env={**env, **({"LOCALAPPDATA": str(profile)} if profile else {})},
                                    timeout=30, check=False)
            assert result.returncode == 0, f"license action failed: {counter}"
            return json.loads(report.read_text())

        assert action("--license-status")["mode"] == "locked"
        evidence["initial"] = "locked"
        denied = subprocess.run([str(exe), "--cli", str(folder / "missing.mp4")], env=env, timeout=30, check=False)
        assert denied.returncode == 1
        assert not list((folder / "profile").rglob("*.db")), "locked CLI created database"
        evidence["locked_cli"] = "denied before database creation"
        request = action("--license-request")["request"]
        now = int(time.time() * 1000)
        token = sign_claims(private, prepare_claims("qa-customer", request, public, now=now))
        activation = folder / "activation.txt"
        activation.write_text(token, encoding="utf-8")
        assert action("--license-activate-file", str(activation))["mode"] == "active"
        assert action("--license-status")["mode"] == "active"
        evidence["activation_reload"] = "active"
        copied_profile = folder / "copied-profile"
        copied_store = copied_profile / "VideoToMarkdownAI" / "license.json"
        copied_store.parent.mkdir(parents=True)
        copied_store.write_bytes((folder / "profile/VideoToMarkdownAI/license.json").read_bytes())
        assert action("--license-status", profile=copied_profile)["mode"] == "locked"
        evidence["copied_profile"] = "locked"
        expired_profile = folder / "expired-profile"
        old_now = now - YEAR_MS - 1000
        expired = LicenseService(expired_profile / "VideoToMarkdownAI/license.json", public, clock=lambda: old_now)
        expired.activate(sign_claims(private, prepare_claims("qa-expired", expired.request_code(), public, now=old_now)))
        assert action("--license-status", profile=expired_profile)["mode"] == "expired"
        evidence["expired"] = "expired"
        renewed = sign_claims(private, prepare_claims("qa-customer", request, public, token, now + 1000))
        activation.write_text(renewed, encoding="utf-8")
        assert action("--license-activate-file", str(activation))["expires_at"] == now + 2 * YEAR_MS
        evidence["renewal"] = "remaining days plus 365"
        activation.unlink()
        # Inspect package inventory: the separate owner tool must be absent.
        from PyInstaller.archive.readers import ZlibArchiveReader

        archive = ZlibArchiveReader(str(ROOT / "build" / args.tag / "VideoToMarkdownAI/PYZ-00.pyz"))
        assert "scripts.license_owner" not in archive.toc
        evidence["owner_module_in_customer"] = False
    evidence["temporary_profiles_and_activation_files"] = "removed"
    (output / "result.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
