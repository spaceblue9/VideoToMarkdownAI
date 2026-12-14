"""HKCU protocol registration for videomd:// (Windows).

- writes HKCU\\Software\\Classes\videomd with URL Protocol + absolute app command
- marks ownership via a dedicated value so uninstall only removes what we own
- unregistration checks ownership before deleting
NOTE: must be verified on a real Windows machine (T204/T205) — winreg is stdlib.
"""
from __future__ import annotations

import sys
from pathlib import Path

PROTOCOL = "videomd"
ROOT_KEY = r"Software\Classes"
OWNER_VALUE = "VideoToMarkdownAI-Owner"


def app_command_line() -> str:
    """Command the OS should run: "<exe>" --open-url "%1" with quoting.

    Dev mode (not frozen): python.exe <repo>\app\bootstrap.py --open-url "%1"
    Frozen (PyInstaller): app.exe --open-url "%1"
    """
    exe = Path(sys.executable).resolve()
    if getattr(sys, "frozen", False):
        return f'"{exe}" --open-url "%1"'
    bootstrap = Path(__file__).resolve().parents[2] / "scripts" / "open_url_dev.py"
    return f'"{exe}" "{bootstrap}" --open-url "%1"'


def register(app_path: str | Path | None = None, *, dry_run: bool = False) -> dict:
    """Register protocol. Returns registry values written (for evidence/tests)."""
    import winreg

    command = app_command_line() if app_path is None else f'"{Path(app_path).resolve()}" --open-url "%1"'
    values = {
        "URL Protocol": "",
        OWNER_VALUE: "VideoToMarkdownAI",
    }
    written = dict(values)
    written["command"] = command
    if dry_run:
        return written
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{ROOT_KEY}\{PROTOCOL}", 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, "URL: Video to Markdown AI")
        for name, val in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        with winreg.CreateKeyEx(k, r"shell\open\command", 0, winreg.KEY_WRITE) as ck:
            winreg.SetValueEx(ck, None, 0, winreg.REG_SZ, command)
    return written


def _is_owned(root) -> bool:
    import winreg

    try:
        with winreg.OpenKey(root, PROTOCOL) as k:
            owner, _ = winreg.QueryValueEx(k, OWNER_VALUE)
            return owner == "VideoToMarkdownAI"
    except OSError:
        return False


def unregister(*, dry_run: bool = False) -> bool:
    """Remove registration only if we own it. Returns True if removed."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ROOT_KEY, 0, winreg.KEY_READ) as root:
            if not _is_owned(root):
                return False  # someone else owns it — never delete
            if not dry_run:
                _delete_tree(winreg, rf"{ROOT_KEY}\{PROTOCOL}")
            return True
    except OSError:
        return False  # not registered


def _delete_tree(winreg, path: str) -> None:
    # delete deepest-first; winreg has no rmtree
    subkeys = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
        i = 0
        while True:
            try:
                subkeys.append(winreg.EnumKey(k, i))
            except OSError:
                break
            i += 1
    for sk in subkeys:
        _delete_tree(winreg, f"{path}\\{sk}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def read_registration() -> dict | None:
    """Evidence helper: current registry state for videomd (None if unregistered)."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{ROOT_KEY}\{PROTOCOL}") as k:
            out = {}
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                    out[name or "(default)"] = val
                except OSError:
                    break
                i += 1
            cmd_key = rf"{ROOT_KEY}\{PROTOCOL}\shell\open\command"
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cmd_key) as ck:
                    out["command"] = winreg.QueryValueEx(ck, None)[0]
            except OSError:
                out["command"] = None
            return out
    except OSError:
        return None
