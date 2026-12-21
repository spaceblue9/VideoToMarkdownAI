"""ฟีเจอร์ #60: ลิงก์ TikTok → ดาวน์โหลด (yt-dlp) → เข้า pipeline เดิม (ใช้ machinery เดียวกับ #50).

กติกาที่ล็อกในเทสต์:
- allowlist TikTok: tiktok.com/www/m + ลิงก์ย่อ vm/vt.tiktok.com/CODE + /t/ path (รวม schemeless)
- host ปลอมแบบ TikTok ถูกปฏิเสธ (suffix trick / userinfo trick — กฎเดียวกับ #50)
- error map เพิ่มเคสเครือข่ายที่พบจริงจาก probe #60: proxy ตอบ 407 + direct ถูก reset
- เสียงที่ TikTok ให้จริง = .mp3 (หลักฐาน probe 2026-12-21) — อยู่ใน formats allowlist แล้ว
- download_media: URL TikTok ผ่าน normalize + opts ชุดเดียวกับ YouTube (ไม่ต่อเน็ต)
- ImportPage: placeholder/แท็บกล่าวถึง YouTube+TikTok; ลิงก์ถูก → worker สร้าง + ล็อกปุ่ม
- หลักฐานจริง (รันกับเน็ต/คลิปสาธารณะ) อยู่ใน docs/TEST_REPORT.md §60 — suite นี้ไม่ต่อเน็ต
"""
from __future__ import annotations

import sys
import types

import pytest

from app.core.errors import VideoInvalid
from app.media.remote_media import (
    ALLOWED_HOSTS,
    AUDIO_FORMAT,
    _map_error,
    download_media,
    validate_media_url,
)

TIKTOK_HOSTS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}


# --- URL allowlist (#60) ---
@pytest.mark.parametrize("url,expect_norm", [
    # คลิปเต็ม (รูปแบบที่ TikTok app/เว็บให้เมื่อ copy link)
    ("https://www.tiktok.com/@scout2015/video/6718335390845095173",
     "https://www.tiktok.com/@scout2015/video/6718335390845095173"),
    ("https://www.tiktok.com/@user/video/7301234567890123456?share_id=x&utm_source=copy",
     "https://www.tiktok.com/@user/video/7301234567890123456?share_id=x&utm_source=copy"),
    # ลิงก์ย่อ (share จากแอป) — yt-dlp follow redirect เอง
    ("https://vm.tiktok.com/ZM8abc123/", "https://vm.tiktok.com/ZM8abc123/"),
    ("https://vt.tiktok.com/ZM8abc123", "https://vt.tiktok.com/ZM8abc123"),
    ("https://www.tiktok.com/t/ZM8abc123/", "https://www.tiktok.com/t/ZM8abc123/"),
    # รูปแบบเก่า mobile
    ("https://m.tiktok.com/v/6718335390845095173.html", "https://m.tiktok.com/v/6718335390845095173.html"),
    # host เปล่า (ไม่มี www)
    ("https://tiktok.com/@user/video/123", "https://tiktok.com/@user/video/123"),
    # schemeless + whitespace + hostพิมพ์ใหญ่ (ตรวจ host แบบ lowercase)
    ("vm.tiktok.com/ZM8abc123", "https://vm.tiktok.com/ZM8abc123"),
    ("  https://www.tiktok.com/@u/video/123  ", "https://www.tiktok.com/@u/video/123"),
    ("https://WWW.TIKTOK.COM/@u/video/1", "https://WWW.TIKTOK.COM/@u/video/1"),
])
def test_validate_accepts_tiktok(url, expect_norm):
    assert validate_media_url(url) == expect_norm


@pytest.mark.parametrize("url", [
    "",
    "   ",
    "https://tiktok.com.evil.com/@u/video/1",        # suffix trick
    "https://vm.tiktok.com.evil.com/ZM8",            # suffix trick บนลิงก์ย่อ
    "https://www.tiktok.com@evil.com/x",             # userinfo trick → host = evil.com
    "https://evil.com/tiktok.com/@u/video/1",
    "notatiktok.com/@u/video/1",                     # schemeless host ปลอม
    "https://www.tiktoks.com/@u/video/1",            # อักขระเกินจาก host จริง
    "https://facebook.com/reel/123",
    "ftp://vm.tiktok.com/x",
    "javascript:alert(1)",
])
def test_validate_rejects_fake_tiktok(url):
    with pytest.raises(VideoInvalid):
        validate_media_url(url)


def test_tiktok_hosts_in_closed_allowlist():
    # กฎ security เดียวกับ #50: ชุด host เป็น closed set — เพิ่มได้ต้องผ่าน review
    assert set(ALLOWED_HOSTS) >= TIKTOK_HOSTS


# --- error map: เคสเครือข่ายที่พบจริงจาก probe #60 ---
def test_map_error_proxy_407():
    msg = ("ERROR: [TikTok] 6718: Unable to download webpage: Failed to perform, "
           "curl: (7) CONNECT tunnel failed, response 407. See https://curl.se/libcurl/c/")
    out = _map_error(msg)
    assert "407" in out and "พร็อกซี" in out


def test_map_error_connection_reset():
    msg = ("ERROR: [TikTok] 6718: Unable to download webpage: Failed to perform, "
           "curl: (35) Recv failure: Connection was reset.")
    out = _map_error(msg)
    assert "Connection reset" in out and "เครือข่าย" in out


# --- ฟอร์แมตเสียงที่ TikTok ให้จริง (.mp3 — หลักฐาน probe #60) ---
def test_tiktok_audio_mp3_supported(tmp_path):
    from app.media.formats import is_supported_media
    assert is_supported_media(tmp_path / "clip [6718335390845095173].mp3")


# --- download_media กับลิงก์ TikTok + fake yt_dlp (ไม่ต่อเน็ต) ---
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

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=False):
            state["url"] = url
            return state.get("script", {})

        def prepare_filename(self, info):
            return state.get("prepared", "")

    mod.YoutubeDL = FakeYoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", mod)
    return state


def test_download_media_tiktok_normalized_url_and_opts(fake_ytdlp, tmp_path):
    f = tmp_path / "clip [6718335390845095173].mp3"
    f.write_bytes(b"x")
    fake_ytdlp["script"] = {"requested_downloads": [{"filepath": str(f)}]}
    out = download_media("vm.tiktok.com/ZM8abc123", tmp_path)  # schemeless
    assert out == f
    assert fake_ytdlp["url"] == "https://vm.tiktok.com/ZM8abc123"  # normalize แล้ว
    assert fake_ytdlp["opts"]["format"] == AUDIO_FORMAT
    assert fake_ytdlp["opts"]["noplaylist"] is True


def test_download_media_fake_tiktok_host_no_network(fake_ytdlp, tmp_path):
    with pytest.raises(VideoInvalid):
        download_media("https://tiktok.com.evil.com/@u/video/1", tmp_path)
    assert "opts" not in fake_ytdlp  # yt-dlp ไม่ถูกสร้างเลย


# --- ImportPage (#60) ---
@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_import_page_mentions_tiktok(qapp, cfg):
    from app.ui.import_dialog import ImportPage

    page = ImportPage(cfg)
    try:
        ph = page.yt_url.placeholderText()
        assert "TikTok" in ph and "tiktok.com/@user/video" in ph
        assert "youtube.com/watch" in ph
        tabs = [page.source_tabs.tabText(i) for i in range(page.source_tabs.count())]
        assert any("TikTok" in t for t in tabs)
    finally:
        page.close()


def test_start_download_valid_tiktok_starts_worker_and_locks(qapp, cfg, tmp_path, monkeypatch):
    """ลิงก์ TikTok ที่ผ่าน allowlist → worker ถูกสร้างด้วย URL ที่ normalize แล้ว + ล็อกปุ่ม."""
    from PySide6 import QtCore

    from app.ui import import_dialog as mod

    page = mod.ImportPage(cfg)
    try:
        started: dict = {}

        class FakeWorker(QtCore.QRunnable):
            def __init__(self, url, dest, ff, with_video, bridge):
                super().__init__()
                started["url"] = url
                started["bridge"] = bridge

            def run(self):  # QRunnable ต้องมี run — เทสต์ไม่รันจริง
                pass

            def cancel(self):
                started["cancelled"] = True

        monkeypatch.setattr(mod, "_DownloadWorker", FakeWorker)
        page.yt_url.setText("vm.tiktok.com/ZM8abc123/")
        page._start_download()
        assert started.get("url") == "https://vm.tiktok.com/ZM8abc123/"
        assert not page.btn_dl.isEnabled()        # ล็อกปุ่มระหว่างรัน (UX rule #50)
        assert page.btn_dl_cancel.isEnabled()
        # worker เสร็จ → ไฟล์เข้า pending + ปลดล็อกปุ่ม (กติกาเดิม #50)
        f = tmp_path / "clip [6718335390845095173].mp3"
        f.write_bytes(b"x")
        started["bridge"].done.emit(str(f))
        assert page.pending == [f]
        assert page.btn_dl.isEnabled() and not page.btn_dl_cancel.isEnabled()
    finally:
        page.close()


def test_start_download_fake_tiktok_host_warns(qapp, cfg, monkeypatch):
    from app.ui import import_dialog as mod

    page = mod.ImportPage(cfg)
    try:
        calls: list[tuple[str, str]] = []
        fake_qt = types.SimpleNamespace(QMessageBox=types.SimpleNamespace(
            information=lambda *a: calls.append(("info", a[-1])),
            warning=lambda *a: calls.append(("warn", a[-1])),
        ))
        monkeypatch.setattr(mod, "QtWidgets", fake_qt)
        page.yt_url.setText("https://tiktok.com.evil.com/@u/video/1")
        page._start_download()
        assert calls and calls[0][0] == "warn"
        assert "TikTok" in calls[0][1]  # ข้อความปฏิเสธกล่าวถึงทั้งสองไซต์
        assert page.btn_dl.isEnabled()  # ไม่ล็อกปุ่มเมื่อไม่เริ่มจริง
    finally:
        page.close()


# --- CLI --url กับ host TikTok ปลอม ---
def test_cli_url_fake_tiktok_host_rc1(monkeypatch):
    monkeypatch.setattr("app.providers.manager.create_provider", lambda p: None)
    from app.main import main

    rc = main(["--url", "https://vm.tiktok.com.evil.com/ZM8"])
    assert rc == 1
