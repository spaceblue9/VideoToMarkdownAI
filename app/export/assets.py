"""T405: export frame assets next to the .md — relative folder (default) or base64 embed.

กติกา:
- โฟลเดอร์ค่าเริ่มต้น: <stem>_frames/ อยู่ข้างไฟล์ .md — .md อ้างอิงด้วย relative path
  (ย้ายทั้งสองโฟลเดอร์พร้อมกันได้; ไม่มีการ absolute path รั่วเข้า .md)
- embed_base64=True: ฝัง data-URI ใน .md (ไฟล์เดียว; ขยายขนาดไฟล์ — มี bound กัน runaway)
- เขียนไฟล์แบบ atomic ต่อไฟล์; ไม่แตะ source video; ไม่เขียนทับ .md เดิม
  (การเขียน .md เป็นหน้าที่ของ markdown.atomic_write_text)
"""
from __future__ import annotations

import base64
import os
from pathlib import Path

from ..core.errors import ExportFailed

# bound กัน .md พองเกินจำเป็นใน embed mode (12 เฟรม x ~300KB -> ~4MB ปกติ)
_MAX_EMBED_TOTAL_BYTES = 32 * 1024 * 1024


def export_frame_assets(evidences: list, out_md: str | Path, *, embed_base64: bool = False) -> None:
    """Fill `image_ref` on every ChapterEvidence in-place (mutates the objects).

    evidences: list[ChapterEvidence] (จาก vision_merge) — ต้องมี source_path ชี้ไฟล์ jpg จริง
    """
    out_md = Path(out_md)
    frames_dir = out_md.parent / f"{out_md.stem}_frames"

    total_embed = 0
    for i, ev in enumerate(evidences):
        src = Path(ev.source_path) if ev.source_path else None
        if src is None or not src.exists():
            # source frame missing -> keep ref empty; renderer skips the image
            ev.image_ref = ""
            continue
        if embed_base64:
            data = src.read_bytes()
            total_embed += len(data)
            if total_embed > _MAX_EMBED_TOTAL_BYTES:
                raise ExportFailed(
                    f"Base64 embed ใหญ่เกินกำหนด ({total_embed / 1e6:.1f} MB) — "
                    "ลดจำนวนเฟรมหรือปิด embed_base64")
            b64 = base64.b64encode(data).decode("ascii")
            ev.image_ref = f"data:image/jpeg;base64,{b64}"
        else:
            frames_dir.mkdir(parents=True, exist_ok=True)
            dst = frames_dir / f"frame_{i:04d}.jpg"
            tmp = dst.with_suffix(".jpg.tmp")
            tmp.write_bytes(src.read_bytes())
            os.replace(tmp, dst)  # atomic per file; replaces our own previous frame
            ev.image_ref = f"{frames_dir.name}/{dst.name}"  # relative to the .md
