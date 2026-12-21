"""Error taxonomy — ทุก error ของระบบมี machine-readable code + Thai user message.

กฎ:
- `code` ใช้ใน UI/log/SQLite (error_code)
- `user_message_th` แสดงผู้ใช้ได้ทันที (Thai)
- `retryable` บ่งชี้ว่า retry ได้ปลอดภัยหรือยัง
"""
from __future__ import annotations


class AppError(Exception):
    """Base class for all application errors."""

    code: str = "E_UNKNOWN"
    retryable: bool = False
    user_message_th: str = "เกิดข้อผิดพลาดที่ไม่ทราบสาเหตุ"

    def __init__(self, detail: str = "", *, code: str | None = None, user_message_th: str | None = None):
        self.detail = detail
        if code:
            self.code = code
        if user_message_th:
            self.user_message_th = user_message_th
        super().__init__(f"[{self.code}] {detail or self.user_message_th}")


# --- media / ffmpeg ---
class FFmpegNotFound(AppError):
    code = "E_FFMPEG_MISSING"
    user_message_th = "ไม่พบ FFmpeg กรุณาติดตั้งหรือระบุ path ใน Settings"


class MediaDownloadError(AppError):
    code = "E_MEDIA_DOWNLOAD"
    user_message_th = "ดาวน์โหลดจาก YouTube/TikTok ไม่สำเร็จ — ตรวจสอบลิงก์/เครือข่ายแล้วลองใหม่"


class ProbeFailed(AppError):
    code = "E_PROBE_FAILED"
    user_message_th = "อ่านข้อมูลวิดีโอไม่สำเร็จ ไฟล์อาจเสียหาย"


class NoAudioStream(AppError):
    code = "E_NO_AUDIO"
    user_message_th = "วิดีโอนี้ไม่มีเสียง ไม่รองรับการถอดเสียง — ไม่สามารถสร้างสรุปได้"


class VideoInvalid(AppError):
    code = "E_VIDEO_INVALID"
    user_message_th = "ไฟล์วิดีโอไม่ถูกต้อง (size/duration/ corrupt)"


class DiskFull(AppError):
    code = "E_DISK_FULL"
    user_message_th = "ดิสก์เต็ม — กรุณาว่างพื้นที่แล้วลองใหม่"


# --- transcription ---
class STTModelUnavailable(AppError):
    code = "E_STT_MODEL"
    user_message_th = "โหลดโมเดล STT ไม่สำเร็จ — ตรวจสอบการเชื่อมต่อหรือใช้โมเดลที่มีอยู่ในเครื่อง"


class TranscriptionFailed(AppError):
    code = "E_STT_FAILED"
    user_message_th = "ถอดเสียงไม่สำเร็จ"


# --- providers ---
class ProviderConfigError(AppError):
    code = "E_PROVIDER_CONFIG"
    # ใช้ทั้งกรณี config ขาด กรณี server ตอบ 4xx (เช่น 405 จาก API prefix ผิด) —
    # ข้อความเดิม "ไม่ครบถ้วน" misleading เมื่อค่าครบแต่ผิด (incident 2026-12-14)
    user_message_th = "การตั้งค่า provider ผิด/ไม่ครบ — ตรวจ base_url, API prefix, Model หรือที่อยู่ server"


class ProviderAuthError(AppError):
    code = "E_PROVIDER_AUTH"
    retryable = False
    user_message_th = "API key ไม่ถูกต้องหรือไม่มีสิทธิ์ (401/403) — ตรวจสอบ key ใน Settings"


class ProviderRateLimited(AppError):
    code = "E_PROVIDER_RATE_LIMIT"
    retryable = True
    user_message_th = "provider ติด rate limit (429) — ระบบจะลองใหม่อัตโนมัติ"


class ProviderTimeout(AppError):
    code = "E_PROVIDER_TIMEOUT"
    retryable = True
    user_message_th = "provider ตอบกลับ timeout — ลองตรวจสอบเครือข่ายหรือเพิ่ม timeout"


class ProviderServerError(AppError):
    code = "E_PROVIDER_SERVER"
    retryable = True
    user_message_th = "provider เกิดข้อผิดพลาดฝั่งเซิร์ฟเวอร์ (5xx)"


class ProviderUnreachable(AppError):
    code = "E_PROVIDER_UNREACHABLE"
    retryable = True
    user_message_th = "เชื่อมต่อ provider ไม่ได้ — ตรวจสอบ URL/เครือข่าย/CA certificate"


class ResponseFormatError(AppError):
    code = "E_BAD_RESPONSE"
    user_message_th = "รูปแบบคำตอบจาก AI ไม่ถูกต้องตาม schema"


class VisionPrivacyError(AppError):
    code = "E_VISION_PRIVACY"
    retryable = False
    user_message_th = (
        "การวิเคราะห์ภาพเฟรมต้องเปิดใช้งานและได้รับอนุมัติ privacy ก่อน "
        "(เฟรมภาพอาจถูกส่งไปยัง AI provider ที่ตั้งค่าไว้)")


# --- summarization validation ---
class UngroundedContent(AppError):
    code = "E_UNGROUNDED"
    user_message_th = "พบเนื้อหาที่ไม่อิง segment จริง — ถูกตัดออกและบันทึกไว้ให้ตรวจสอบ"


# --- export ---
class ExportFailed(AppError):
    code = "E_EXPORT_FAILED"
    user_message_th = "export ไฟล์ไม่สำเร็จ — ตรวจสอบสิทธิ์การเขียนโฟลเดอร์ปลายทาง"


class OutputExists(AppError):
    code = "E_OUTPUT_EXISTS"
    user_message_th = "มีไฟล์ output อยู่แล้ว — เลือก revision ใหม่หรือยืนยันการเขียนทับ"


# --- player / protocol ---
class InvalidProtocolUri(AppError):
    code = "E_INVALID_URI"
    retryable = False
    user_message_th = "URI ไม่ถูกต้องหรือถูกบล็อกเพื่อความปลอดภัย"


class VideoNotFound(AppError):
    code = "E_VIDEO_NOT_FOUND"
    user_message_th = "ไม่พบวิดีโอที่ map กับ ID นี้ — กรุณา relink ไฟล์"


class PlayerNotFound(AppError):
    code = "E_PLAYER_MISSING"
    user_message_th = "ไม่พบโปรแกรมเล่นวิดีโอ (mpv/VLC) — ตั้งค่าใน Settings"


class PlayerLaunchFailed(AppError):
    code = "E_PLAYER_FAILED"
    user_message_th = "เปิดวิดีโอไม่สำเร็จ"


CODE_TO_CLASS: dict[str, type[AppError]] = {}
for _cls in (
    AppError, FFmpegNotFound, MediaDownloadError, ProbeFailed, NoAudioStream, VideoInvalid, DiskFull,
    STTModelUnavailable, TranscriptionFailed, ProviderConfigError, ProviderAuthError,
    ProviderRateLimited, ProviderTimeout, ProviderServerError, ProviderUnreachable,
    ResponseFormatError, UngroundedContent, ExportFailed, OutputExists,
    InvalidProtocolUri, VideoNotFound, PlayerNotFound, PlayerLaunchFailed,
):
    CODE_TO_CLASS[_cls.code] = _cls


def error_to_row(exc: BaseException) -> tuple[str, str]:
    """Return (error_code, error_message) for persistence."""
    if isinstance(exc, AppError):
        return exc.code, f"{exc.user_message_th} | detail: {exc.detail}"[:2000]
    return "E_UNEXPECTED", f"{type(exc).__name__}: {exc}"[:2000]
