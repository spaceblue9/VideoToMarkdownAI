"""T402: optional vision/OCR adapter for slide frames — privacy-gated.

กติกา:
- ปิดเป็นค่าเริ่มต้น (VisionConfig.enabled=False) — ไม่มี egress หากไม่เปิดเอง
- เปิดแล้วต้อง privacy_approved=True (ผู้ใช้ยืนยันว่าเฟรมอาจถูกส่งไป provider)
- provider cloud (openrouter) ถูกบังคับ cloud_opt_in ชั้น config อยู่แล้ว
- prompt ห้ามแต่งเนื้อหา: สิ่งที่ไม่เห็น/ไม่ชัด ต้องทำเครื่องหมาย [ไม่ชัด]
- output ผ่าน sanitize_ai_text กัน garble model leak (บทเรียนจาก live run)
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field

from ..core.config import VisionConfig
from ..core.errors import ResponseFormatError, VisionPrivacyError
from ..export.markdown import sanitize_ai_text
from ..media.frames import FrameRef
from ..providers.base import extract_json

VISION_SYSTEM_PROMPT = """คุณคือผู้ช่วยอ่านภาพเฟรมจากวิดีโอ (สไลด์นำแสดง/โค้ด/หน้าจอ)

กติกาสำคัญ:
- อธิบายเฉพาะสิ่งที่เห็นในภาพจริง ๆ เท่านั้น — ห้ามแต่งเนื้อหาสไลด์เอง
- ข้อความที่ไม่อ่านออก/เบลอ ให้ใส่ [ไม่ชัด] ณ จุดนั้น
- ถ้าในภาพมีโค้ด/คำสั่งโปรแกรม ให้ set contains_code = true และถอดความโค้ดเท่าที่มั่นใจ
- ตอบเป็น JSON เท่านั้น รูปแบบ:
{"description": "<อธิบายสิ่งที่เห็นเป็นภาษาไทย>", "contains_code": <true หรือ false>, "uncertain_spans": ["<ข้อความที่ไม่มั่นใจ>"]}"""

_MAX_JSON_RETRIES = 2


@dataclass
class VisionNote:
    """One analyzed frame — always carries its true source timestamp (T404)."""

    t_seconds: float
    image_path: str          # absolute path of the exported frame (jpg)
    description: str         # Thai, model-generated, sanitized
    contains_code: bool = False
    uncertain_spans: list[str] = field(default_factory=list)
    provider_id: str = ""


def check_vision_privacy(vision_cfg: VisionConfig) -> None:
    """Raise VisionPrivacyError unless the feature is enabled AND approved.

    Called before any frame leaves the machine (egress policy AC-10 style).
    """
    if not vision_cfg.enabled:
        return  # feature off — pipeline skips entirely (no egress)
    if not vision_cfg.privacy_approved:
        raise VisionPrivacyError(
            "vision.enabled=true แต่ privacy_approved=false — "
            "ต้องยืนยันการส่งเฟรมภาพไป provider อย่างชัดเจนก่อน")


class VisionAnalyzer:
    def __init__(self, provider, vision_cfg: VisionConfig):
        check_vision_privacy(vision_cfg)
        self.provider = provider
        self.cfg = vision_cfg

    async def analyze_frame(self, frame: FrameRef, *, context_hint: str = "") -> VisionNote:
        """Send one frame (base64 data-URI, OpenAI vision format) -> VisionNote."""
        raw_bytes = open(frame.path, "rb").read()  # noqa: SIM115 - analyzer lifetime is one call
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        hint = f" ({context_hint})" if context_hint else ""
        user_text = (
            f"VISION_JSON — ภาพเฟรมจากวิดีโอที่เวลา t={frame.t_seconds:.1f}s{hint} "
            "อธิบายสิ่งที่เห็นตาม schema ใน system prompt"
        )
        messages = [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": user_text},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ]},
        ]
        last_err: Exception | None = None
        for _ in range(_MAX_JSON_RETRIES + 1):
            text = await self.provider.generate("", messages, temperature=0.1)
            try:
                data = extract_json(text)
                break
            except Exception as e:
                last_err = e
        else:
            raise ResponseFormatError(f"vision JSON ไม่ถูกต้องหลัง retry: {last_err}")

        description = sanitize_ai_text(str(data.get("description", "") or ""))
        uncertain = [sanitize_ai_text(str(s)) for s in (data.get("uncertain_spans") or [])
                     if str(s).strip()]
        return VisionNote(
            t_seconds=frame.t_seconds,
            image_path=str(frame.path),
            description=description,
            contains_code=bool(data.get("contains_code", False)),
            uncertain_spans=uncertain,
            provider_id=str(getattr(self.provider, "id", "unknown")),
        )
