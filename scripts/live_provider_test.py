"""Live provider test — health check + list models (+ optional one short generate).

ใช้งาน:
  python scripts/live_provider_test.py                     # health + list models
  python scripts/live_provider_test.py --generate          # + เรียก generate 1 ครั้งสั้น ๆ

ไม่พิมพ์ API key ออกมาทุกกรณี; อ่าน config จาก %LOCALAPPDATA%\\VideoToMarkdownAI\\config.json
Exit code: 0 = ผ่าน, 1 = ล้มเหลว
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import AppConfig  # noqa: E402
from app.providers.manager import create_provider  # noqa: E402


def main() -> int:
    do_generate = "--generate" in sys.argv
    cfg = AppConfig.load()
    pcfg = cfg.provider
    print(f"provider : {pcfg.provider_id}")
    print(f"base_url : {pcfg.base_url}")
    print(f"model_id : {pcfg.model_id}")
    print(f"ca_bundle: {pcfg.ca_bundle_path or '(default)'}")

    provider = create_provider(pcfg)

    ok = asyncio.run(provider.health_check())
    print(f"health   : {'OK' if ok else 'FAIL'}")

    try:
        models = asyncio.run(provider.list_models())
        print(f"models   : {len(models)} model(s)")
        for m in models[:20]:
            mark = " <- configured" if m == pcfg.model_id else ""
            print(f"  - {m}{mark}")
        if pcfg.model_id and pcfg.model_id not in models:
            print(f"WARNING: model_id ที่ตั้งค่าไว้ไม่อยู่ในรายการ ({pcfg.model_id})")
    except Exception as e:  # noqa: BLE001
        print(f"list_models FAILED: {type(e).__name__}: {e}")
        return 1

    if do_generate:
        try:
            out = asyncio.run(provider.generate(
                pcfg.model_id,
                [{"role": "user", "content": "ตอบคำเดียวว่า OK"},],
                temperature=0.0,
            ))
            print(f"generate : OK -> {out[:80]!r}")
        except Exception as e:  # noqa: BLE001
            print(f"generate FAILED: {type(e).__name__}: {e}")
            return 1

    print("RESULT   : PASS" if ok else "RESULT   : FAIL (health)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
