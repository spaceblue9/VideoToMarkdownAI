"""Build separate Owner, Customer or License Manager Inno Setup installers.

Use pre-built payloads. Keys, profiles and generated QA packages cannot be shipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = {"owner": "VideoToMarkdownAI-Owner", "customer": "VideoToMarkdownAI", "manager": "VideoToMarkdownAI-LicenseManager"}


def build(source: Path, flavor: str, tag: str, compiler: Path):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", tag):
        raise ValueError("Use an ASCII tag: letters, numbers, dash or underscore")
    source = source.resolve(strict=True)
    exe_name = "VideoToMarkdownAI-LicenseManager.exe" if flavor == "manager" else "VideoToMarkdownAI.exe"
    exe = source / exe_name
    if not exe.is_file() or not (source / "_internal").is_dir():
        raise ValueError("Use the complete PyInstaller package, including _internal")
    if any("customer-qa" in part.lower() for part in source.parts) or (source / "QA_ONLY.txt").exists():
        raise ValueError("Synthetic QA packages must never be distributed")
    for file in source.rglob("*"):
        if file.is_symlink():
            raise ValueError("Package must not contain symbolic links")
        if file.is_file() and (file.name.lower() in {"private.pem", "owner-key.dpapi", "license.json", ".env"}
                               or file.suffix.lower() == ".dpapi" or "private-key" in file.name.lower()):
            raise ValueError("Package contains private keys or local profile data")
    if flavor != "manager" and (source / "VideoToMarkdownAI-LicenseManager.exe").exists():
        raise ValueError("The owner manager must be a separate installer")
    if flavor != "manager":
        with tempfile.TemporaryDirectory(prefix="videomd-package-check-") as temporary:
            report = Path(temporary) / "status.json"
            subprocess.run([str(exe), "--license-status", "--license-report", str(report)], timeout=45, check=True,
                           env={**os.environ, "LOCALAPPDATA": temporary})
            status = json.loads(report.read_text())
        if flavor == "owner" and status["mode"] != "development":
            raise ValueError("Owner installer requires an owner/development payload")
        if flavor == "customer" and (status["mode"] != "locked" or status["message"] != "กรุณาเปิดใช้สิทธิ์"):
            raise ValueError("Customer payload requires a valid embedded public key")
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    output = ROOT / "dist" / ("installers-" + tag)
    output.mkdir(parents=True, exist_ok=True)
    stem = f"{NAMES[flavor]}-Setup-{version}-{tag}"
    setup = output / (stem + ".exe")
    if setup.exists():
        raise FileExistsError("Installer already exists; choose a new tag")
    work = ROOT / "build" / ("installer-" + tag + "-" + flavor)
    work.mkdir(parents=True, exist_ok=False)
    with exe.open("rb") as stream:
        payload_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    info = {
        "product": NAMES[flavor], "edition": flavor, "version": version, "build_tag": tag,
        "built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "payload_exe_sha256": payload_digest,
    }
    if flavor == "owner":
        info["license_policy"] = "Owner/development edition. Not for customer distribution."
    manifest = work / "package-info.json"
    manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    defines = {
        "Flavor": flavor, "PackageDir": str(source), "PackageVersion": version,
        "InstallerOutput": str(output), "InstallerName": stem, "PackageInfo": str(manifest),
        "ManualFile": str(ROOT / "docs/LICENSING.md"),
    }
    with (work / "compile.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(compiler), "/Q", *(f"/D{k}={v}" for k, v in defines.items()),
                        str(ROOT / "installer/VideoToMarkdownAI.iss")],
                       cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
    with setup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    (output / (stem + ".sha256")).write_text(f"{digest}  {setup.name}\n", encoding="ascii")
    print(json.dumps({"installer": str(setup), "bytes": setup.stat().st_size, "sha256": digest}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--flavor", choices=NAMES, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--compiler", type=Path, default=Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"))
    args = parser.parse_args()
    build(args.source, args.flavor, args.tag, args.compiler)


if __name__ == "__main__":
    main()
