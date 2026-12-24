"""PyInstaller entry point (T501). Dev equivalent: python -m app.main

Windowed builds (--noconsole) get sys.stdout/stderr = None; redirect to
devnull so print() calls in CLI/selftest paths cannot crash the frozen app.
The exit code remains the contract (--open-url rc, --selftest rc).
"""
from __future__ import annotations

import os
import sys

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 — process-lifetime handle
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 — process-lifetime handle

from app.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
