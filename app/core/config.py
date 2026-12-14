"""App configuration — profiles, paths, non-secret settings.

กฎความปลอดภัย:
- ไม่มี API key/token ใด ๆ ในไฟล์ config
- secrets เก็บใน Windows Credential Manager (app.storage.secrets)
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

APP_NAME = "VideoToMarkdownAI"
APP_DIR_NAME = "VideoToMarkdownAI"
CONFIG_VERSION = 1


def app_data_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    d = base / APP_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class ProviderConfig:
    """Provider settings (no secrets — key lives in credential vault)."""

    provider_id: str = "openwebui"  # openwebui | ollama | lmstudio | openrouter | mock
    base_url: str = ""
    api_prefix: str = ""            # e.g. "" or "/open-webui"
    model_id: str = ""
    timeout_seconds: float = 120.0
    max_retries: int = 3
    ca_bundle_path: str = ""        # optional enterprise CA
    allow_insecure_http: bool = False  # explicit opt-in for plain-HTTP local hosts
    cloud_opt_in: bool = False      # required for openrouter
    # บั๊ก #35: เครือข่ายบางแห่งบังคับผ่าน HTTP proxy (PowerShell/เบราว์เซอร์อ่านจาก
    # IE settings อัตโนมัติ แต่ Python httpx ไม่) → ผู้ใช้กรอก proxy ขององค์กรเอง
    proxy_url: str = ""             # e.g. http://proxy.corp:8080 — ว่าง = direct

    def validate_for_use(self) -> None:
        from .errors import ProviderConfigError

        if not self.provider_id:
            raise ProviderConfigError("provider_id ว่าง")
        if self.provider_id == "mock":
            return
        if not self.base_url:
            raise ProviderConfigError(f"provider {self.provider_id}: ต้องระบุ base_url")
        if not self.base_url.startswith(("http://", "https://")):
            raise ProviderConfigError("base_url ต้องเริ่มด้วย http:// หรือ https://")
        if self.base_url.startswith("http://") and not self.allow_insecure_http:
            raise ProviderConfigError(
                "base_url เป็น HTTP ไม่เข้ารหัส — ต้องเปิด allow_insecure_http อย่างชัดเจน (policy ออนกริด)")
        if not self.model_id:
            raise ProviderConfigError(f"provider {self.provider_id}: ต้องระบุ model_id")
        if self.provider_id == "openrouter" and not self.cloud_opt_in:
            raise ProviderConfigError(
                "OpenRouter เป็น cloud provider — ต้อง opt-in อย่างชัดเจน (cloud_opt_in) "
                "ก่อนเสมอ (policy: ไม่มี cloud fallback อัตโนมัติ)")


@dataclass
class VisionConfig:
    """T402: visual enrichment (frame analysis) — privacy-gated, default OFF."""

    enabled: bool = False               # ปิดก่อนเสมอ — ผู้ใช้ต้องเปิดเอง
    privacy_approved: bool = False      # อนุมัติชัดเจนว่าเฟรมภาพถูกส่งไป provider ได้
    max_frames_per_video: int = 12      # bound ค่า API/เวลา ต่อวิดีโอ
    frame_interval_s: float = 15.0      # candidate sampling interval
    max_candidate_frames: int = 40      # cap ก่อน dedup/export
    embed_base64: bool = False          # T405: true = ฝัง data-URI ใน .md (ไฟล์เดียว)

    def validate_for_use(self) -> None:
        """Bound checks only - privacy gate lives in vision.check_vision_privacy."""
        from .errors import ProviderConfigError

        if self.max_frames_per_video < 1:
            raise ProviderConfigError("vision.max_frames_per_video ต้อง >= 1")
        if self.frame_interval_s <= 0:
            raise ProviderConfigError("vision.frame_interval_s ต้อง > 0")
        if self.max_candidate_frames < self.max_frames_per_video:
            raise ProviderConfigError(
                "vision.max_candidate_frames ต้อง >= max_frames_per_video (กัน dedup ไม่พอ)")


@dataclass
class AppConfig:
    version: int = CONFIG_VERSION
    profile: str = "local"  # local | enterprise | cloud
    output_dir: str = ""
    ffmpeg_path: str = ""    # optional override; else search PATH + tools/
    ffprobe_path: str = ""
    stt_model: str = "small"           # faster-whisper model name or local path
    stt_device: str = "auto"           # auto | cpu | cuda
    stt_compute_type: str = "int8"     # default CPU int8
    stt_language: str = ""             # "" = auto-detect, or "th"/"en"
    stt_vad: bool = True
    max_chunk_chars: int = 12000       # transcript chars per LLM call (safety margin)
    chunk_overlap_segments: int = 2
    player_path: str = ""              # mpv.exe or vlc.exe override
    provider: ProviderConfig = field(default_factory=ProviderConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    # บั๊ก #34: snapshot การตั้งค่า non-secret แยกต่อ provider (base_url/model/CA ฯลฯ)
    # เพื่อหน้า Settings สลับ provider แล้วโหลดค่าของ provider นั้นกลับinstead of
    # แสดงค่าค้างของ provider ก่อนหน้า — ไม่มี secret ในนี้เด็ดขาด
    provider_profiles: dict = field(default_factory=dict)
    template_dir: str = ""             # T406: optional user template override folder
    summary_length_preset: str = "medium"  # T406: short | medium | detailed
    ui_font_scale: float = 1.0
    debug_log_transcript: bool = False  # redacted by default; explicit opt-in only

    # --- persistence ---
    @property
    def config_path(self) -> Path:
        return app_data_dir() / "config.json"

    def save(self) -> None:
        data = asdict(self)
        # สร้างโฟลเดอร์ถ้ายังไม่มี (บั๊ก #23: เดิม write ล้วน — ถ้า app_data_dir
        # ยังไม่เกิดจะ FileNotFoundError; GUI flow อาจไม่โดนเพราะ setup_logging
        # สร้าง logs/ ก่อน แต่ caller อื่น (wizard/CLI/test) ต้องปลอดภัยในตัวเอง)
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.config_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.config_path)  # atomic

    @classmethod
    def load(cls, path: Path | None = None) -> AppConfig:
        p = path or cls().config_path
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            known = {f.name for f in fields(cls)}
            kwargs = {k: v for k, v in raw.items() if k in known}
            if "provider" in raw and isinstance(raw["provider"], dict):
                pk = {f.name for f in fields(ProviderConfig)}
                kwargs["provider"] = ProviderConfig(**{k: v for k, v in raw["provider"].items() if k in pk})
            if "vision" in raw and isinstance(raw["vision"], dict):
                vk = {f.name for f in fields(VisionConfig)}
                kwargs["vision"] = VisionConfig(**{k: v for k, v in raw["vision"].items() if k in vk})
            cfg = cls(**kwargs)
        else:
            cfg = cls()
        # env overrides (placeholders only — never secrets)
        if os.environ.get("VIDEOMD_PROFILE"):
            cfg.profile = os.environ["VIDEOMD_PROFILE"]
        return cfg

    # --- resolved paths ---
    def resolved_ffmpeg(self) -> tuple[str, str]:
        """Return (ffmpeg, ffprobe) executable paths; raise FFmpegNotFound if absent."""
        from .errors import FFmpegNotFound

        candidates_ff = [self.ffmpeg_path, _find_in_path("ffmpeg.exe"), _find_in_tools()]
        candidates_fp = [self.ffprobe_path, _find_in_path("ffprobe.exe"), _find_in_tools(probe=True)]
        ff = next((c for c in candidates_ff if c and Path(c).exists()), "")
        fp = next((c for c in candidates_fp if c and Path(c).exists()), "")
        if not ff:
            raise FFmpegNotFound("ติดตั้ง FFmpeg หรือตั้ง ffmpeg_path ใน config")
        if not fp:
            # ffprobe is required for metadata validation
            raise FFmpegNotFound("ไม่พบ ffprobe — ติดตั้ง FFmpeg แบบเต็ม (bundle ffmpeg+ffprobe)")
        return ff, fp


def _find_in_path(name: str) -> str:
    from shutil import which

    return which(name) or ""


def _find_in_tools(probe: bool = False) -> str:
    """Search bundled/repo tools/ffmpeg/bin (dev checkout + frozen, T501)."""
    from .paths import resource_root

    root = resource_root()
    name = "ffprobe.exe" if probe else "ffmpeg.exe"
    p = root / "tools" / "ffmpeg" / "bin" / name
    return str(p) if p.exists() else ""
