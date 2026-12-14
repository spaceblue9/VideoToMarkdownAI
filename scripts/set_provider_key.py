"""ตั้งค่า API key ของ provider ลง Windows Credential Manager อย่างปลอดภัย

- พิมพ์ key แบบซ่อน (ไม่แสดงบนจอ, ไม่อยู่ใน command history)
- ไม่ได้เขียนลงไฟล์ config/log ใด ๆ — ไปที่ Credential Manager เท่านั้น
  (service: VideoToMarkdownAI, user: provider:<id>)

ใช้งาน:
  python scripts/set_provider_key.py openwebui
  python scripts/set_provider_key.py openrouter
"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.storage import secrets  # noqa: E402


def main() -> int:
    pid = sys.argv[1] if len(sys.argv) > 1 else "openwebui"
    if secrets.has_api_key(pid):
        print(f"provider '{pid}' มี key อยู่แล้ว")
        ans = input("เขียนทับ? (y/N): ").strip().lower()
        if ans != "y":
            print("ยกเลิก")
            return 0
    key = getpass.getpass(f"API key ของ '{pid}' (ไม่แสดงบนจอ): ")
    if not key.strip():
        print("key ว่าง — ยกเลิก")
        return 1
    secrets.set_api_key(pid, key.strip())
    print(f"บันทึกแล้ว: Windows Credential Manager -> service 'VideoToMarkdownAI', user 'provider:{pid}'")
    print(f"ยืนยัน: {secrets.has_api_key(pid)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
