"""ฟีเจอร์ #50: ลิงก์ YouTube → ดาวน์โหลด (yt-dlp) → เข้า pipeline เดิม.

กติกาที่ล็อกในเทสต์:
- media/remote_media.py: URL allowlist (youtube.com/youtu.be/music/m — host ปลอมถูกปฏิเสธ),
  opts ที่ส่งให้ yt-dlp (format/noplaylist/ffmpeg_location/merge mp4),
  progress hook (fraction + cancel), error map ภาษาไทย, การresolveไฟล์ปลายทาง
- media/formats.py: .webm (bestaudio ของ YouTube) อยู่ใน allowlist ตั้งแต่ #50
- ImportPage: แถบลิงก์ YouTube/TikTok + progress + ล็อกปุ่มระหว่างรัน + ไฟล์เข้า pending
- CLI: --url (headless) — ลิงก์ไม่ถูกต้อง → rc=1
หลักฐานจริง (รันกับเน็ต/คลิปสาธารณะ) อยู่ใน docs/TEST_REPORT.md §5o — suite นี้ไม่ต่อเน็ต
"""
from __future__ import annotations

import sys
import types

import pytest

from app.core.errors import MediaDownloadError, VideoInvalid
from app.media.remote_media import (
    ALLOWED_HOSTS,
    AUDIO_FORMAT,
    VIDEO_FORMAT,
    _fmt_stage,
    _map_error,
    default_download_dir,
    download_media,
    validate_media_url,
)


# --- URL allowlist ---
@pytest.mark.parametrize("url,expect_norm", [
    ("https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://www.youtube.com/watch?v=jNQXAC9IVRw"),
    ("https://youtube.com/watch?v=abc&t=1", "https://youtube.com/watch?v=abc&t=1"),
    ("https://youtu.be/jNQXAC9IVRw", "https://youtu.be/jNQXAC9IVRw"),
    ("https://m.youtube.com/watch?v=abc", "https://m.youtube.com/watch?v=abc"),
    ("https://music.youtube.com/watch?v=abc", "https://music.youtube.com/watch?v=abc"),
    ("http://www.youtube.com/watch?v=abc", "http://www.youtube.com/watch?v=abc"),
    ("youtu.be/jNQXAC9IVRw", "https://youtu.be/jNQXAC9IVRw"),          # schemeless
    ("www.youtube.com/watch?v=abc", "https://www.youtube.com/watch?v=abc"),
    ("  https://youtu.be/x  ", "https://youtu.be/x"),                   # whitespace
])
def test_validate_accepts_youtube(url, expect_norm):
    assert validate_media_url(url) == expect_norm


@pytest.mark.parametrize("url", [
    "",
    "   ",
    "https://evil.com/watch?v=abc",
    "https://youtube.com.evil.com/watch?v=abc",      # suffix trick
    "https://notyoutube.com/x",
    "https://vimeo.com/123",
    "javascript:alert(1)",
    "ftp://youtube.com/x",
    "youtu.beX/abc",                                  # schemeless host ปลอม
    "https://youtube.com@evil.com/x",                 # userinfo trick → host = evil.com
])
def test_validate_rejects_non_youtube(url):
    with pytest.raises(VideoInvalid):
        validate_media_url(url)


def test_allowlist_is_closed_set():
    # กฎ security:เพิ่ม host ได้ต้องผ่าน code review — ล็อกชุด host ไว้ (#50 YouTube + #60 TikTok)
    expected = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
                "youtu.be", "www.youtu.be",
                "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}
    assert set(ALLOWED_HOSTS) == expected


# --- error map + progress format ---
@pytest.mark.parametrize("msg,th_key", [
    ("This video is private", "ส่วนตัว"),
    ("Video unavailable", "ไม่พร้อมใช้งาน"),
    ("The uploader has not made this video available in your country", "จำกัดพื้นที่"),
    ("Sign in to confirm your age", "จำกัดอายุ"),
    ("This video is members only", "สมาชิก"),
    ("ERROR: Unsupported URL: https://example.com", "ไม่ใช่ลิงก์ YouTube"),
])
def test_map_error_thai(msg, th_key):
    assert th_key in _map_error(msg)


def test_map_error_unknown_falls_through():
    out = _map_error("some weird yt-dlp failure 12345")
    assert "weird yt-dlp failure" in out


def test_fmt_stage_shows_progress():
    d = {"downloaded_bytes": 50, "total_bytes": 100, "speed": 1_000_000, "eta": 7}
    s = _fmt_stage(d)
    assert "50%" in s and "เหลือ ~7 วิ" in s


def test_fmt_stage_empty():
    assert _fmt_stage({}) == "เริ่มดาวน์โหลด…"


# --- default download dir ---
def test_default_download_dir_under_output(cfg, tmp_path):
    d = default_download_dir(cfg.output_dir)
    assert d == tmp_path / "out" / "downloads"
    assert d.is_dir()


def test_default_download_dir_localappdata_fallback(tmp_path):
    import os
    d = default_download_dir("")
    assert "VideoToMarkdownAI" in str(d)
    assert str(tmp_path) in str(os.environ["LOCALAPPDATA"])
    assert d.is_dir()


# --- .webm อยู่ใน allowlist (#50) ---
def test_webm_supported(tmp_path):
    from app.media.formats import is_supported_media
    assert is_supported_media(tmp_path / "clip.webm")


# --- download_media กับ fake yt_dlp (ไม่ต่อเน็ต) ---
@pytest.fixture
def fake_ytdlp(monkeypatch):
    mod = types.ModuleType("yt_dlp")

    class DownloadError(Exception):
        pass

    mod.utils = types.SimpleNamespace(DownloadError=DownloadError)
    state: dict = {}

    class FakeYoutubeDL:
        def __init__(self, opts):
            state["opts"] = opts
            state["instance"] = self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=False):
            state["url"] = url
            if state.get("fire_hooks"):
                event = state.get("hook_event") or {}
                for h in state["opts"]["progress_hooks"]:
                    h(event)
            script = state.get("script")
            if isinstance(script, Exception):
                raise script
            return script or {}

        def prepare_filename(self, info):
            return state.get("prepared", "")

    mod.YoutubeDL = FakeYoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", mod)
    return state


def test_download_opts_audio_default(fake_ytdlp, tmp_path):
    fake_ytdlp["script"] = {}
    fake_ytdlp["prepared"] = str(tmp_path / "missing.webm")  # ไม่มีไฟล์ → raise
    with pytest.raises(MediaDownloadError):
        download_media("https://youtu.be/abc", tmp_path)
    opts = fake_ytdlp["opts"]
    assert opts["format"] == AUDIO_FORMAT
    assert opts["noplaylist"] is True
    assert "merge_output_format" not in opts
    assert "%(id)s" in opts["outtmpl"]


def test_download_opts_video_merge_mp4(fake_ytdlp, tmp_path):
    fake_ytdlp["script"] = {}
    fake_ytdlp["prepared"] = str(tmp_path / "missing.mp4")
    with pytest.raises(MediaDownloadError):
        download_media("https://youtu.be/abc", tmp_path, with_video=True)
    opts = fake_ytdlp["opts"]
    assert opts["format"] == VIDEO_FORMAT
    assert opts["merge_output_format"] == "mp4"


def test_download_ffmpeg_location_is_dir(fake_ytdlp, tmp_path, ffmpeg_paths):
    ff = ffmpeg_paths[0]
    fake_ytdlp["script"] = {}
    fake_ytdlp["prepared"] = str(tmp_path / "missing.webm")
    with pytest.raises(MediaDownloadError):
        download_media("https://youtu.be/abc", tmp_path, ffmpeg_path=ff)
    from pathlib import Path
    assert Path(fake_ytdlp["opts"]["ffmpeg_location"]) == Path(ff).parent


def test_download_resolves_requested_downloads(fake_ytdlp, tmp_path):
    f = tmp_path / "Me at the zoo [abc].webm"
    f.write_bytes(b"x")
    fake_ytdlp["script"] = {"requested_downloads": [{"filepath": str(f)}]}
    out = download_media("https://youtu.be/abc", tmp_path)
    assert out == f
    assert fake_ytdlp["url"] == "https://youtu.be/abc"


def test_download_prepare_filename_fallback(fake_ytdlp, tmp_path):
    f = tmp_path / "existing [abc].m4a"
    f.write_bytes(b"x")
    fake_ytdlp["script"] = {"title": "existing", "id": "abc"}  # ไม่มี requested_downloads
    fake_ytdlp["prepared"] = str(f)
    out = download_media("https://youtu.be/abc", tmp_path)
    assert out == f


def test_download_progress_hook_fraction(fake_ytdlp, tmp_path):
    f = tmp_path / "c.webm"
    f.write_bytes(b"x")
    fake_ytdlp["script"] = {"requested_downloads": [{"filepath": str(f)}]}
    seen: list[tuple[str, float]] = []
    download_media("https://youtu.be/abc", tmp_path,
                     progress_cb=lambda stage, frac: seen.append((stage, frac)))
    assert seen == []  # ยังไม่มีอะไร — hook ยังไม่ถูกเรียก
    hook = fake_ytdlp["opts"]["progress_hooks"][0]
    hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100,
          "speed": 500_000, "eta": 3})
    hook({"status": "finished", "downloaded_bytes": 100, "total_bytes": 100})
    assert "50%" in seen[0][0] and seen[0][1] == pytest.approx(0.5)
    assert seen[1][1] == 1.0


def test_download_fire_hooks_via_ytdlp(fake_ytdlp, tmp_path):
    """fake yt-dlp ยิง progress_hooks ให้จริงระหว่าง extract_info (เหมือนของจริง)."""
    f = tmp_path / "c.webm"
    f.write_bytes(b"x")
    fake_ytdlp["script"] = {"requested_downloads": [{"filepath": str(f)}]}
    fake_ytdlp["fire_hooks"] = True
    fake_ytdlp["hook_event"] = {"status": "downloading", "downloaded_bytes": 1,
                                "total_bytes": 2}
    seen: list[float] = []
    download_media("https://youtu.be/abc", tmp_path,
                     progress_cb=lambda s, fr: seen.append(fr))
    assert seen and seen[0] == pytest.approx(0.5)


def test_download_cancel_via_hook(fake_ytdlp, tmp_path):
    fake_ytdlp["fire_hooks"] = True
    with pytest.raises(MediaDownloadError, match="ยกเลิก"):
        download_media("https://youtu.be/abc", tmp_path, cancel_cb=lambda: True)


def test_download_private_video_thai(fake_ytdlp, tmp_path):
    import yt_dlp as fmod  # fake module ที่ patch เข้า sys.modules แล้ว
    fake_ytdlp["script"] = fmod.utils.DownloadError("This video is private")
    with pytest.raises(MediaDownloadError, match="ส่วนตัว"):
        download_media("https://youtu.be/abc", tmp_path)


def test_download_generic_exception_mapped(fake_ytdlp, tmp_path):
    fake_ytdlp["script"] = OSError("disk gone")
    with pytest.raises(MediaDownloadError, match="ไม่ทราบสาเหตุ"):
        download_media("https://youtu.be/abc", tmp_path)


def test_download_invalid_url_before_any_network(fake_ytdlp, tmp_path):
    with pytest.raises(VideoInvalid):
        download_media("https://evil.com/x", tmp_path)
    assert "opts" not in fake_ytdlp  # yt-dlp ไม่ถูกสร้างเลย


# --- ImportPage UI (#50) ---
@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def _page(qapp, cfg):
    from app.ui.import_dialog import ImportPage

    return ImportPage(cfg)


def test_import_page_yt_widgets(qapp, cfg):
    page = _page(qapp, cfg)
    try:
        assert "YouTube" in page.yt_url.placeholderText()
        assert page.btn_dl.isEnabled()
        assert not page.btn_dl_cancel.isEnabled()   # ยังไม่มีดาวน์โหลด → ยกเลิกไม่ได้
        assert page.dl_bar.maximum() == 100
        assert page.chk_with_video.isChecked() is False
    finally:
        page.close()


def test_start_download_empty_url_shows_info(qapp, cfg, monkeypatch):
    import types as _t

    from app.ui import import_dialog as mod

    page = _page(qapp, cfg)  # สร้าง widget ก่อน — patch ทีหลัง: กระทบเฉพาะ dialog calls
    try:
        calls: list[str] = []
        fake_qt = _t.SimpleNamespace(QMessageBox=_t.SimpleNamespace(
            information=lambda *a: calls.append("info"),
            warning=lambda *a: calls.append("warn"),
        ))
        monkeypatch.setattr(mod, "QtWidgets", fake_qt)
        page.yt_url.setText("   ")
        page._start_download()
        assert calls == ["info"]
        assert page.btn_dl.isEnabled()  # ไม่ล็อกปุ่มเมื่อไม่เริ่มจริง
    finally:
        page.close()


def test_start_download_evil_url_warns(qapp, cfg, monkeypatch):
    import types as _t

    from app.ui import import_dialog as mod

    page = _page(qapp, cfg)
    try:
        calls: list[tuple[str, str]] = []
        fake_qt = _t.SimpleNamespace(QMessageBox=_t.SimpleNamespace(
            information=lambda *a: calls.append(("info", a[-1])),
            warning=lambda *a: calls.append(("warn", a[-1])),
        ))
        monkeypatch.setattr(mod, "QtWidgets", fake_qt)
        page.yt_url.setText("https://youtube.com.evil.com/x")
        page._start_download()
        assert calls and calls[0][0] == "warn"
        assert "YouTube" in calls[0][1]
        assert page.btn_dl.isEnabled()
    finally:
        page.close()


def test_on_dl_done_adds_to_pending(qapp, cfg, tmp_path):
    page = _page(qapp, cfg)
    try:
        f = tmp_path / "clip [abc].webm"
        f.write_bytes(b"x")
        page._on_dl_done(str(f))
        assert page.pending == [f]
        assert "clip" in page.files_label.text()
        # ปุ่มกลับสู่สภาวะปกติหลังเสร็จ
        assert page.btn_dl.isEnabled() and not page.btn_dl_cancel.isEnabled()
    finally:
        page.close()


def test_download_worker_reports_via_bridge(qapp, cfg, tmp_path, monkeypatch):
    """บั๊ก #27/#31: worker รายงานผลผ่าน bridge — ทดสอบตรง ๆ (same thread = direct)."""
    from app.ui import import_dialog as mod

    f = tmp_path / "dl.webm"
    f.write_bytes(b"x")
    seen: dict = {}

    def fake_download(url, dest, *, ffmpeg_path="", with_video=False,
                      progress_cb=None, cancel_cb=None):
        progress_cb("50%", 0.5)
        return f

    monkeypatch.setattr("app.media.remote_media.download_media", fake_download)
    bridge = mod._DownloadBridge()
    bridge.progress.connect(lambda s, fr: seen.setdefault("progress", (s, fr)))
    bridge.done.connect(lambda p: seen.setdefault("done", p))
    bridge.fail.connect(lambda m: seen.setdefault("fail", m))
    worker = mod._DownloadWorker("https://youtu.be/abc", tmp_path, "ff", False, bridge)
    worker.run()
    assert seen.get("progress") == ("50%", 0.5)
    assert seen.get("done") == str(f)
    assert "fail" not in seen
    assert worker.wait_finished(0)


def test_download_worker_fail_emits_thai(qapp, cfg, tmp_path, monkeypatch):
    from app.ui import import_dialog as mod

    seen: dict = {}

    def boom(*a, **k):
        raise MediaDownloadError("ลิงก์เสีย")

    monkeypatch.setattr("app.media.remote_media.download_media", boom)
    bridge = mod._DownloadBridge()
    bridge.fail.connect(lambda m: seen.setdefault("fail", m))
    mod._DownloadWorker("https://youtu.be/abc", tmp_path, "ff", False, bridge).run()
    assert "ลิงก์เสีย" in seen["fail"]


# --- CLI --url ---
def test_cli_url_invalid_rc1(monkeypatch):
    monkeypatch.setattr("app.providers.manager.create_provider", lambda p: None)
    from app.main import main

    rc = main(["--url", "https://evil.example.com/watch?v=x"])
    assert rc == 1


# --- บั๊ก #59: ขอบล่างเวอร์ชัน yt-dlp ที่ bundle ใน exe ---
def test_installed_ytdlp_meets_minimum():
    """YouTube เปลี่ยน player → yt-dlp เก่า (2026.3.x) ล้ม HTTP 403 ทุกคลิป (#59).

    exe bundle yt-dlp จาก .venv ตอน build (PyInstaller) — ถ้า venv มีเวอร์ชันเก่า
    exe ที่ ship จะพังโดยที่ไม่มีใครทราบ เทสต์นี้ทำให้ "venv เวอร์ชันเก่า" กลายเป็น
    เทสต์แดงก่อน build เสมอ. ขอบล่าง 2026.12.12 = เวอร์ชันที่ดาวน์โหลดคลิปที่
    ล้มจริงสำเร็จแล้ว 2026-12-18
    """
    import re

    import yt_dlp

    m = re.match(r"(\d{4})\.(\d+)", yt_dlp.version.__version__)
    assert m, f"รูปแบบเวอร์ชัน yt-dlp ไม่คาดคิด: {yt_dlp.version.__version__}"
    year, month = int(m.group(1)), int(m.group(2))
    assert (year, month) >= (2026, 12), (
        f"yt-dlp {yt_dlp.version.__version__} เก่ากว่าขอบล่าง 2026.12 — "
        "YouTube จะตอบ 403 ทุกคลิป (บั๊ก #59); แก้: "
        ".venv\\Scripts\\python -m pip install -U yt-dlp แล้ว build ใหม่"
    )
