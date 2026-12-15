"""Round 4: realtime translation service — แปลท่อน STT ผ่าน provider ที่ผู้ใช้ตั้งไว้.

Privacy gate (บังคับ 2 ชั้นตามแพทเทิร์นบั๊ก #17):
- ชั้น config: `translation_availability()` ตรวจก่อนเปิดใช้ — mock/ไม่ได้ตั้ง provider = ปิด,
  openrouter ต้องมี cloud_opt_in ชัดเจน, validate_for_use ต้องผ่าน
- ชั้น provider: `create_provider()` เรียก `config.validate_for_use()` อยู่แล้ว

กติกาเดิมที่ยังใช้: ไม่มี implicit cloud fallback — translation ล้ม = รายงาน error
แล้วหยุดแปล (ไม่สลับ provider เอง, การอัด/ถอดเสียงยังทำงานต่อ)
"""
from __future__ import annotations

import re

#: อักษรไทย (U+0E00..U+0E7F) — ใช้แยกภาษาแบบ heuristic สำหรับโหมด auto
THAI_RE = re.compile(r"[\u0e00-\u0e7f]")

#: bound ความยาวข้อความต่อคำเรียกหนึ่งครั้ง (กัน prompt บวมจาก STT ผิดปกติ)
MAX_INPUT_CHARS = 2000

LANG_CHOICE_AUTO = "auto"   # ต้นฉบับไทย -> อังกฤษ, มิฉะนั้น -> ไทย
LANG_CHOICE_TH = "th"
LANG_CHOICE_EN = "en"

# บั๊ก #43: translation ล้มจาก error ชั่วคราวครั้งเดียวไม่ควรตายทั้งเซสชัน
# (incident 2026-12-15: server TLS restart ชั่วคราว → การแปลทั้งการอัดหยุด)
#: backoff ต่อท่อน — retry ท่อนเดิมสูงสุด len(TRANSIENT_RETRY_DELAYS)+1 ครั้ง
TRANSIENT_RETRY_DELAYS: tuple[float, ...] = (2.0, 5.0)
#: transient fail ติดต่อกันครบเท่านี้จึงหยุดแปลทั้งเซสชัน (emit error ครั้งเดียว)
MAX_TRANSIENT_CONSECUTIVE = 3

#: marker ที่บ่งชี้ปัญหา certificate/TLS — ใช้ให้คำแนะนำ CA bundle
_SSL_MARKERS = ("certificate_verify_failed", "ssl:", "certificate")


def is_transient_translation_error(exc: BaseException) -> bool:
    """True = retry ได้ (network/TLS/timeout/429/5xx); False = หยุดทันที.

    AppError ตัดตาม flag `retryable` ของ taxonomy; exception ดิบจาก httpx
    (TransportError = ConnectError/Timeout ฯลฯ) + ssl.SSLError ถือว่า transient
    เสมอ — เป็นระดับเครือข่าย ไม่ใช่ความผิดของ config
    """
    from ..core.errors import AppError

    if isinstance(exc, AppError):
        return bool(exc.retryable)
    try:
        import httpx

        if isinstance(exc, httpx.TransportError):
            return True
    except ImportError:  # pragma: no cover
        pass
    import ssl

    return isinstance(exc, ssl.SSLError)


def describe_translation_error(exc: BaseException) -> str:
    """ข้อความเป็นภาษาผู้ใช้ — error TLS/CA จะได้คำแนะนำที่ปฏิบัติได้จริง (#43)."""
    from ..core.errors import AppError

    msg = str(exc)
    low = msg.lower()
    if any(m in low for m in _SSL_MARKERS):
        return (f"{msg} — ตรวจ CA bundle ของ provider ใน Settings → Provider "
                "(cert ฝั่ง server อาจต่ออายุ/เปลี่ยน — กด Test Connection หลังแก้)")
    if isinstance(exc, AppError):
        return f"{exc.user_message_th} — {msg}" if msg else exc.user_message_th
    return msg


def translation_availability(cfg) -> tuple[bool, str, str]:
    """ตรวจว่าแปลได้ไหม — คืน (ok, reason, destination_label).

    reason แสดงเมื่อ ok=False, destination_label แสดงเมื่อ ok=True
    (ผู้ใช้ต้องเห็นชัดว่าข้อความจะถูกส่งไป.where ใดก่อนกด Record)
    """
    p = cfg.provider
    if not p.provider_id or p.provider_id == "mock":
        return False, ("ยังไม่ได้ตั้งค่า AI provider — ไปที่ Settings ก่อนเปิดใช้การแปล "
                       "(การถอดเสียง(STT)ยังทำงานในเครื่องตามปกติ)"), ""
    try:
        p.validate_for_use()
    except Exception as e:
        return False, f"ตั้งค่า provider ไม่ครบ: {e}", ""
    if p.provider_id == "openrouter" and not p.cloud_opt_in:
        # บั๊ก #17: enforce 2 ชั้น (config level ที่นี่ + provider level ใน OpenRouterProvider)
        return False, ("OpenRouter เป็น cloud provider — ต้อง opt-in (cloud_opt_in) "
                       "ใน Settings ก่อนใช้การแปล"), ""
    return True, "", f"{p.provider_id} @ {p.base_url}"


def resolve_target_lang(text: str, choice: str) -> str:
    """เลือกภาษาเป้าหมาย: ผู้ใช้เลือกตรงก็ใช้ทันที, auto = สลับจากภาษาต้นฉบับ.

    heuristic (pure — test ได้): นับอักษรไทย vs latin — ไทยมากกว่า/เท่ากัน(และมีไทย)
    = ต้นฉบับไทย -> แปลอังกฤษ; มิฉะนั้น -> แปลไทย
    """
    if choice in (LANG_CHOICE_TH, LANG_CHOICE_EN):
        return choice
    thai = len(THAI_RE.findall(text))
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    if thai > 0 and thai >= latin:
        return LANG_CHOICE_EN
    return LANG_CHOICE_TH


def translation_messages(text: str, target_lang: str) -> list[dict]:
    """Messages สำหรับ provider.generate — คำสั่งกระชับ, ห้ามอธิบาย, คืนเฉพาะคำแปล."""
    lang_name = "Thai (ไทย)" if target_lang == LANG_CHOICE_TH else "English"
    system = (
        "You are a subtitle translator. Translate the given text accurately and naturally. "
        f"Output ONLY the translation in {lang_name} — no explanations, no quotes, no notes. "
        "Keep numbers, names and technical terms as-is when no natural translation exists."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": text[:MAX_INPUT_CHARS]},
    ]


class TranslationService:
    """ห่อ provider.generateเป็นการแปลคำเดียว — async (เรียกจาก worker thread ผ่าน asyncio.run)."""

    def __init__(self, provider, *, max_input_chars: int = MAX_INPUT_CHARS):
        self.provider = provider
        self.max_input_chars = max_input_chars

    async def translate(self, text: str, target_lang: str) -> str:
        text = text.strip()
        if not text:
            return ""
        if len(text) > self.max_input_chars:
            text = text[: self.max_input_chars]
        out = await self.provider.generate("", translation_messages(text, target_lang),
                                           temperature=0.1)
        out = (out or "").strip()
        # กัน model ครอบคำแปลด้วย quote/ฟอง — ตัดเฉพาะขอบนอก
        if len(out) >= 2 and out[0] == out[-1] and out[0] in "\"'“‘":
            out = out[1:-1].strip()
        return out
