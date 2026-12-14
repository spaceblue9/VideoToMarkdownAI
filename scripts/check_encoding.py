"""Guard: flag likely-garbled characters (CJK/Korean/Vietnamese-only) in source & docs.

The project language mix is Thai + English (+ ASCII punctuation). Occurrences of
Han/Hangul or Vietnamese-specific latin extensions are almost always copy/paste
garble from model output. Run: python scripts/check_encoding.py
Exit code 1 if suspects found.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SUSPECT = re.compile(
    r"[\u4e00-\u9fff\u3400-\u4dbf\uac00-\ud7af]"  # CJK + Hangul
    r"|[\u01A0-\u01BF\u1E00-\u1EFF]"              # Vietnamese-only latin ext
    r"|[\u0400-\u04FF]"                           # Cyrillic
    r"|[\u0370-\u03FF]"                           # Greek
)
SKIP_DIRS = {".venv", "tools", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", "build"}
SUFFIXES = {".py", ".md", ".j2", ".toml", ".txt", ".lock", ".example", ".ps1", ".yaml", ".yml"}
# Lines containing this marker are exempt — for tests that intentionally include
# garble-script fixtures (e.g. sanitizer tests). Never use for real content.
ALLOW_MARKER = "guard:allow-cjk"


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    bad = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in SUFFIXES:
            continue
        if SKIP_DIRS & set(p.parts):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if ALLOW_MARKER in line:
                continue
            for m in SUSPECT.finditer(line):
                bad += 1
                ctx = line.strip()[:90].encode("ascii", "replace").decode()
                print(f"{p.relative_to(root)}:{i}: U+{ord(m.group()):04X} :: {ctx}")
    print(f"suspect chars: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
