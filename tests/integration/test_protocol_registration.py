"""Real Windows HKCU protocol registration round-trip (T204/T205).

Touches the live registry (HKCU only, current user) and restores state in
`finally`. Skips entirely if videomd:// is already registered by something
else on this machine — we never disturb foreign registrations.
"""
from __future__ import annotations

import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows registry only")


def _already_registered():
    from app.player.installer_registration import read_registration

    return read_registration() is not None


def test_register_unregister_roundtrip():
    from app.player import installer_registration as reg

    if _already_registered():
        pytest.skip("videomd:// already registered on this machine — refusing to disturb")
    try:
        written = reg.register()
        assert written["URL Protocol"] == ""
        assert written["VideoToMarkdownAI-Owner"] == "VideoToMarkdownAI"

        state = reg.read_registration()
        assert state is not None, "registration not visible after register()"
        assert state.get("(default)") == "URL: Video to Markdown AI"
        assert state.get("URL Protocol") == ""
        cmd = state.get("command") or ""
        assert "--open-url" in cmd and "%1" in cmd, f"unexpected command: {cmd!r}"

        assert reg.unregister() is True
        assert reg.read_registration() is None
    finally:
        # never leave our test registration behind
        if reg.read_registration() is not None:
            reg.unregister()


def test_unregister_refuses_foreign_registration():
    import winreg

    from app.player import installer_registration as reg

    if _already_registered():
        pytest.skip("videomd:// already registered on this machine — refusing to disturb")
    root_path = rf"{reg.ROOT_KEY}\{reg.PROTOCOL}"
    # simulate another app owning the scheme (no owner marker)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, root_path, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, "SomeOtherApp", 0, winreg.REG_SZ, "x")
    try:
        assert reg.unregister() is False  # ownership guard: never delete foreign keys
        assert reg.read_registration() is not None  # still intact
    finally:
        reg._delete_tree(winreg, root_path)  # clean up the simulated key


def test_register_dry_run_writes_nothing():
    from app.player.installer_registration import register

    if _already_registered():
        pytest.skip("videomd:// already registered on this machine")
    before = reg_state()
    written = register(dry_run=True)
    assert "--open-url" in written["command"]
    assert reg_state() == before  # unchanged


def reg_state():
    from app.player.installer_registration import read_registration

    return read_registration()
