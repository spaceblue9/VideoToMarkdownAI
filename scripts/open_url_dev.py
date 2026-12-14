"""Dev-mode entry for protocol invocation: python scripts/open_url_dev.py --open-url "videomd://..."

ใช้เมื่อลงทะเบียน protocol จาก source checkout (ยังไม่ได้ build เป็น exe)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.player.open_url import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
