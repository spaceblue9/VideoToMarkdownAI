"""YouTube downloader (#50) — วางลิงก์ → ดาวน์โหลด → ส่งเข้า pipeline เดิม.

ใช้ yt-dlp (Python API) + ffmpeg ที่ bundle มาแล้วกับแอป (ffmpeg_location).
กติกา:
- URL ถูกจำกัดด้วย allowlist (youtube.com / youtu.be / music / m) — host อื่นถูกปฏิเสธ
- ค่าเริ่มต้น = เสียงล้วน (bestaudio, ไม่ re-encode → ได้ .webm/opus หรือ .m4a)
  with_video=True → bestvideo+bestaudio merge เป็น .mp4 (สำหรับ Vision วิเคราะห์ภาพ)
- ความคืบหน้าผ่าน progress_cb(stage, 0..1) + ยกเลิกได้ผ่าน cancel_cb
- error map เป็นภาษาไทย (YoutubeDownloadError) — ไม่มี fallback ซ้ำ/site อื่นแบบเงียบ ๆ
- v1: ไม่มี cookies (คลิป login/age-restricted ไม่รองรับ), noplaylist (ดึงคลิปเดียว)
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

from ..core.errors import VideoInvalid, YoutubeDownloadError

log = logging.getLogger(__name__)

# allowlist เข้มงวด (#50) — เฉพาะ host ฝั่ง YouTube เท่านั้น
ALLOWED_HOSTS = frozenset({
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtu.be", "www.youtu.be",
})

# format strategy — เสียงล้วนไม่ re-encode (bestaudio ของ YouTube = webm/opus หรือ m4a)
AUDIO_FORMAT = "bestaudio/best"
VIDEO_FORMAT = "bestvideo*+bestaudio/best"

ProgressFn = Callable[[str, float], None]  # (stage, 0..1) — signature เดียวกับ pipeline

# ข้อความ yt-dlp (อังกฤษ) → คำอธิบายภาษาไทย; ตรวจจาก lowercased message
_ERROR_MAP: tuple[tuple[str, str], ...] = (
    ("private video", "วิดีโอนี้เป็นส่วนตัว (private)"),
    ("is private", "วิดีโอนี้เป็นส่วนตัว (private)"),
    ("video unavailable", "วิดีโอนี้ไม่พร้อมใช้งาน (อาจถูกลบหรือซ่อน)"),
    ("available in your country", "วิดีโอนี้จำกัดพื้นที่ (region-locked)"),
    ("sign in to confirm your age", "คลิปจำกัดอายุต้อง login — ยังไม่รองรับในเวอร์ชันนี้"),
    ("members only", "คลิปนี้เป็นของสมาชิก channel — ยังไม่รองรับในเวอร์ชันนี้"),
    ("join this channel", "คลิปนี้เป็นของสมาชิก channel — ยังไม่รองรับในเวอร์ชันนี้"),
    ("unsupported url", "นี่ไม่ใช่ลิงก์ YouTube ที่รองรับ"),
    ("not a valid url", "นี่ไม่ใช่ลิงก์ YouTube ที่รองรับ"),
)


def validate_youtube_url(url: str) -> str:
    """ตรวจ allowlist — คืน URL ที่ normalize แล้ว; ไม่ใช่ YouTube → VideoInvalid.

    ยอมแปะแบบไม่มี scheme ได้ (เช่น "youtu.be/xxx") เฉพาะเมื่อขึ้นต้นด้วย host
    ที่อยู่ใน allowlist — host ปลอม (youtube.com.evil.com) ถูกปฏิเสธเสมอ
    (ตรวจ netloc จริงจาก urlparse ไม่ใช่การ match สตริงดิบ)
    """
    u = (url or "").strip()
    if not u:
        raise VideoInvalid("ยังไม่ได้วางลิงก์ YouTube")
    if not urlparse(u).scheme:
        head = u.split("/", 1)[0].lower()
        if head not in ALLOWED_HOSTS:
            raise VideoInvalid(f"รองรับเฉพาะลิงก์ YouTube: {u[:80]}")
        u = "https://" + u
    try:
        p = urlparse(u)
    except ValueError as e:
        raise VideoInvalid(f"ลิงก์ไม่ถูกต้อง: {u[:80]}") from e
    if p.scheme not in ("http", "https"):
        raise VideoInvalid(f"รองรับเฉพาะ http(s): {u[:80]}")
    host = (p.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise VideoInvalid(f"รองรับเฉพาะลิงก์จาก YouTube: {u[:80]}")
    return u


def default_download_dir(output_dir: str = "") -> Path:
    """โฟลเดอร์ดาวน์โหลด: <output_dir>/downloads; ไม่มี output_dir →
    %LOCALAPPDATA%\\VideoToMarkdownAI\\downloads (ตาม pattern auto-save .wav #45)."""
    if output_dir:
        d = Path(output_dir) / "downloads"
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        d = Path(base) / "VideoToMarkdownAI" / "downloads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _map_error(msg: str) -> str:
    low = msg.lower()
    for key, th in _ERROR_MAP:
        if key in low:
            return f"{th} ({msg[:150]})"
    return f"ดาวน์โหลดไม่สำเร็จ: {msg[:200]}"


def _fmt_stage(d: dict) -> str:
    """progress dict จาก yt-dlp → สตริงสั้น ๆ สำหรับแสดงผู้ใช้."""
    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
    done = d.get("downloaded_bytes", 0) or 0
    parts: list[str] = []
    if total:
        frac = done / total
        parts.append(f"{frac * 100:.0f}%")
        parts.append(f"{done / 1e6:.1f}/{total / 1e6:.1f} MB")
    speed = d.get("speed")
    if speed:
        parts.append(f"{speed / 1e6:.2f} MB/s")
    eta = d.get("eta")
    if eta is not None:
        parts.append(f"เหลือ ~{eta} วิ")
    return " · ".join(parts) if parts else "เริ่มดาวน์โหลด…"


def download_youtube(
    url: str,
    dest_dir: str | Path,
    *,
    ffmpeg_path: str = "",
    with_video: bool = False,
    progress_cb: ProgressFn | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    """ดาวน์โหลด YouTube → คืน path ของไฟล์ที่ดาวน์โหลด (รันใน worker thread เท่านั้น).

    raises: VideoInvalid (URL ไม่ผ่าน allowlist), YoutubeDownloadError (ดาวน์โหลดล้มเหลว)
    """
    clean = validate_youtube_url(url)  # ตรวจก่อน — ไม่ต้องโหลดโมดูลหนักถ้า URL ปลอม
    import yt_dlp  # local import: โมดูลหนัก — โหลดเฉพาะเมื่อผู้ใช้กดดาวน์โหลดจริง

    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)

    opts: dict = {
        "format": VIDEO_FORMAT if with_video else AUDIO_FORMAT,
        "noplaylist": True,          # ลิงก์ playlist → ดึงเฉพาะคลิปที่ระบุ (v1)
        "quiet": True,
        "noprogress": True,          # suppress yt-dlp progress เดิม — ใช้ hook ของเราเอง
        "no_warnings": True,
        "outtmpl": str(dest / "%(title).100B [%(id)s].%(ext)s"),
        "retries": 2,
    }
    if with_video:
        opts["merge_output_format"] = "mp4"
    if ffmpeg_path:
        # yt-dlp รับ either ไฟล์ exe หรือโฟลเดอร์ที่มี ffmpeg — ส่งโฟลเดอร์
        opts["ffmpeg_location"] = str(Path(ffmpeg_path).parent)

    state = {"cancelled": False}

    def _hook(d: dict) -> None:
        if cancel_cb and cancel_cb():
            state["cancelled"] = True
            raise yt_dlp.utils.DownloadError("cancelled by user")
        if progress_cb is None:
            return
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            frac = (d.get("downloaded_bytes", 0) or 0) / total if total else 0.0
            progress_cb(_fmt_stage(d), min(max(frac, 0.0), 1.0))
        elif status == "finished":
            progress_cb("ดาวน์โหลดเสร็จ — กำลังประมวลผล…", 1.0)

    opts["progress_hooks"] = [_hook]

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(clean, download=True)
            path: Path | None = None
            req = (info or {}).get("requested_downloads") or []
            if req and req[0].get("filepath"):
                cand = Path(req[0]["filepath"])
                if cand.exists():
                    path = cand
            if path is None:
                # กรณีไฟล์มีอยู่แล้ว (yt-dlp ข้าม) หรือ filepath ไม่ปรากฏ — ใช้ prepare_filename
                prepared = str(ydl.prepare_filename(info or {}) or "")
                if prepared:
                    cand = Path(prepared)
                    if cand.exists():
                        path = cand
    except yt_dlp.utils.DownloadError as e:
        if state["cancelled"]:
            raise YoutubeDownloadError("ยกเลิกการดาวน์โหลดแล้ว") from e
        raise YoutubeDownloadError(_map_error(str(e))) from e
    except YoutubeDownloadError:
        raise
    except Exception as e:  # noqa: BLE001 — map ทุกอย่างให้ผู้ใช้เข้าใจได้
        raise YoutubeDownloadError(f"เกิดข้อผิดพลาดที่ไม่ทราบสาเหตุ: {e}"[:300]) from e

    if path is None or not path.exists():
        raise YoutubeDownloadError("ดาวน์โหลดจบแล้วแต่ไม่พบไฟล์ในโฟลเดอร์ปลายทาง")
    log.info("youtube download done: %s (%.1f MB)", path.name, path.stat().st_size / 1e6)
    return path
