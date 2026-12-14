"""Runtime resource path resolution — dev checkout vs PyInstaller frozen (T501).

Single source of truth for "where do bundled resources live":
- dev checkout: repo root (templates/, tools/ffmpeg, tools/models)
- frozen (PyInstaller onedir): sys._MEIPASS == dist/<app>/_internal,
  populated via --add-data at build time (scripts/build_windows.ps1)
"""
from __future__ import annotations

import sys
from pathlib import Path


def resource_root() -> Path:
    """Root directory for bundled resources (templates/, tools/...)."""
    if getattr(sys, "frozen", False):
        # PyInstaller >= 6 onedir: _MEIPASS points at the _internal folder.
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        # Fallback: resources shipped next to the executable.
        return Path(sys.executable).parent
    # app/core/paths.py -> parents[2] == repo root
    return Path(__file__).resolve().parents[2]
