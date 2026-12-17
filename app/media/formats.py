"""ฟอร์แมตไฟล์สื่อที่รองรับ (#49, #50) — ค่าอ้างอิงกลางที่ UI/CLI/probe ใช้ร่วมกัน.

เดิม Import รับเฉพาะ .mp4 hardcode; #49 ขยายเป็นทุกฟอร์แมตที่
ffmpeg (BtbN GPL build ที่ bundle มาด้วย) ถอดรหัสเสียงได้ —
ไฟล์ .wav/.mp3 จากหน้า Record นำเข้าคิวตรง ๆ ได้เลย ไม่ต้องแปลงก่อน;
#50 เพิ่ม .webm (YouTube bestaudio = webm/opus จาก yt-dlp — ไม่ re-encode)
"""
from __future__ import annotations

from pathlib import Path

SUPPORTED_SUFFIXES = frozenset({
    ".mp4", ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".webm",
})
SUPPORT_FILTER = (
    "Video/Audio (*.mp4 *.wav *.mp3 *.m4a *.aac *.flac *.ogg *.opus *.wma *.webm)"
    ";All files (*)"
)


def is_supported_media(p: Path) -> bool:
    return p.suffix.lower() in SUPPORTED_SUFFIXES


def scan_media_files(folder: Path, *, recursive: bool) -> list[Path]:
    """ไฟล์สื่อที่รองรับในโฟลเดอร์ (ไม่รวมโฟลเดอร์ย่อยเมื่อ recursive=False)."""
    it = folder.rglob("*") if recursive else folder.glob("*")
    return sorted(p for p in it if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
