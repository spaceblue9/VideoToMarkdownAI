"""Video to Markdown AI — entry point.

Modes:
  python -m app.main                 -> GUI
  python -m app.main --open-url URI  -> protocol handler (no GUI main window)
  python -m app.main --cli FILE ...  -> headless pipeline (automation/testing)
"""
from __future__ import annotations

import argparse
import logging
import sys


def setup_logging() -> logging.Logger:
    from .storage.db import default_db_path  # reuse app data dir helper

    log_dir = default_db_path().parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "app.log", encoding="utf-8"),
            logging.StreamHandler(sys.stderr),
        ],
    )
    # transcript bodies ไม่ถูก log โดยค่าเริ่มต้น (blueprint 7.3)
    return logging.getLogger("videomd")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="videomd", description="Video to Markdown AI")
    parser.add_argument("--open-url", metavar="URI", help="process videomd:// deep link")
    parser.add_argument("--cli", nargs="*", metavar="MEDIA",
                        help="headless: process media files (mp4/wav/mp3/...)")
    parser.add_argument("--url", nargs="*", metavar="MEDIA_URL",
                        help="headless: download YouTube/TikTok link(s) then process (#50, #60)")
    parser.add_argument("--with-video", action="store_true",
                        help="download with video stream (mp4) for --url (vision analysis)")
    parser.add_argument("--output-dir", help="output folder for --cli")
    license_actions = parser.add_mutually_exclusive_group()
    license_actions.add_argument("--license-status", action="store_true", help="show offline license status")
    license_actions.add_argument("--license-request", action="store_true", help="create/show this profile's request code")
    license_actions.add_argument("--license-activate-file", metavar="FILE", help="activate from a UTF-8 license file")
    parser.add_argument("--license-report", metavar="FILE", help="save license result as JSON (new file only)")
    parser.add_argument("--register-protocol", action="store_true", help="register videomd:// handler")
    parser.add_argument("--unregister-protocol", action="store_true")
    parser.add_argument("--selftest", action="store_true",
                        help="verify import chain + bundled resources; exit 0 = OK (T501/T507)")
    parser.add_argument("--print-registration", action="store_true",
                        help="print current videomd:// registry state (evidence helper)")
    args = parser.parse_args(argv)

    if args.license_report and not (args.license_status or args.license_request or args.license_activate_file):
        parser.error("--license-report requires a license action")

    log = setup_logging()

    if args.license_status or args.license_request or args.license_activate_file:
        return _run_license_action(args)

    if args.selftest:
        return _run_selftest()

    if args.print_registration:
        from .player.installer_registration import read_registration

        reg = read_registration()
        if reg is None:
            print("videomd:// not registered")
        else:
            for k, v in reg.items():
                print(f"{k} = {v}")
        return 0

    if args.register_protocol or args.unregister_protocol:
        from .player.installer_registration import register, unregister

        if args.register_protocol:
            info = register()
            print(f"registered videomd:// -> {info.get('command')}")
            return 0
        ok = unregister()
        print("unregistered (owned)" if ok else "not registered / not owned — nothing removed")
        return 0

    if args.open_url:
        from .player.open_url import main as open_url_main

        return open_url_main(["--open-url", args.open_url])

    if args.cli is not None or args.url:
        return _run_cli(args, log)

    return _run_gui(log)


def _run_license_action(args) -> int:
    import json
    from dataclasses import asdict
    from pathlib import Path

    from .licensing import service

    current = service()
    try:
        request = current.request_code() if args.license_request else None
        if args.license_activate_file:
            path = Path(args.license_activate_file)
            if path.stat().st_size > 4096:
                raise ValueError("Invalid license file")
            current.activate(path.read_text(encoding="utf-8-sig").strip())
        result = asdict(current.status())
        if request:
            result["request"] = request
        rc = 0
    except Exception:
        result = {"mode": "error", "message": "ทำรายการสิทธิ์ไม่ได้ กรุณาตรวจไฟล์/รหัสเครื่อง/โปรไฟล์"}
        rc = 1
    text = json.dumps(result, ensure_ascii=True)
    if args.license_report:
        try:
            with Path(args.license_report).open("x", encoding="utf-8") as stream:
                stream.write(text)
        except OSError:
            return 1
    else:
        print(text)
    return rc


def _run_selftest() -> int:
    """Frozen/dev smoke check: import native chains + resolve bundled resources.

    Exit 0 = everything importable/resolvable (print may go to devnull in
    windowed builds — the exit code is the contract for T507 clean-machine).
    """
    import importlib
    from pathlib import Path

    from .core.paths import resource_root

    ok = True
    checks = [
        ("jinja2", None), ("yaml", None), ("httpx", None), ("keyring", None),
        ("PySide6.QtWidgets", None), ("faster_whisper", None), ("ctranslate2", None),
        ("pyaudiowpatch", None),  # Round 3: Record page (WASAPI loopback)
        ("yt_dlp", None),         # #50: ดาวน์โหลด YouTube
    ]
    for name, _ in checks:
        try:
            importlib.import_module(name)
            print(f"OK   import {name}")
        except Exception as e:  # noqa: BLE001 — selftest reports everything
            ok = False
            print(f"FAIL import {name}: {e}")
    # #53: importing faster-whisper is insufficient when PyAV's API changes.
    # Decode synthetic silence without loading a model or accessing the network.
    try:
        import io
        import wave

        from faster_whisper.audio import decode_audio

        sample = io.BytesIO()
        with wave.open(sample, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 1600)
        sample.seek(0)
        if not len(decode_audio(sample)):
            raise RuntimeError("audio decoder returned no samples")
        print("OK   audio decode (faster-whisper / PyAV)")
    except Exception as e:
        ok = False
        print(f"FAIL audio decode: {e}")
    root = resource_root()
    for label, p in [
        ("template", root / "templates" / "default_th.md.j2"),
        ("ffmpeg", root / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"),
        ("ffprobe", root / "tools" / "ffmpeg" / "bin" / "ffprobe.exe"),
        ("stt model (small)", root / "tools" / "models" / "faster-whisper-small"),
    ]:
        if p.exists():
            print(f"OK   {label}: {p}")
        else:
            # model missing is a warning (Hub fallback), ffmpeg/template are required
            required = "model" not in label
            ok = ok and (not required)
            print(f"{'FAIL' if required else 'WARN'} {label}: not found: {p}")
    # bug #32 gate: faster-whisper VAD asset ต้องมีใน bundle (frozen exe resolve
    # ผ่าน get_assets_path() ชี้ _internal/faster_whisper/assets — ถ้า build ไม่
    # collect-data faster_whisper job STT จะล้ม ONNXRuntimeError NO_SUCHFILE ตอน runtime)
    try:
        from faster_whisper.utils import get_assets_path

        vad_asset = Path(get_assets_path()) / "silero_vad_v6.onnx"
        if vad_asset.exists():
            print(f"OK   vad asset (silero): {vad_asset}")
        else:
            ok = False
            print(f"FAIL vad asset (silero): not found: {vad_asset} "
                  "(build ต้องมี --collect-data faster_whisper)")
    except Exception as e:  # noqa: BLE001 — เวอร์ชันไม่มี VAD asset = ข้ามได้
        print(f"WARN vad asset check skipped: {e}")
    print("SELFTEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def _run_cli(args, log) -> int:
    from .licensing import LicenseError, require_active

    try:
        require_active()
    except LicenseError as exc:
        print(exc.user_message_th, file=sys.stderr)
        return 1
    from .core.config import AppConfig
    from .core.errors import AppError
    from .core.pipeline import run_pipeline
    from .providers.manager import create_provider
    from .storage.db import Database
    cfg = AppConfig.load()
    if args.output_dir:
        cfg.output_dir = args.output_dir
    db = Database()
    provider = None
    if cfg.provider.provider_id == "mock":
        # explicit opt-in only (config says "mock"): deterministic offline provider
        # for demo/CI. GUI path still rejects mock (not in the production registry).
        from .providers.mock import MockProvider

        provider = MockProvider()
    else:
        provider = create_provider(cfg.provider)
    rc = 0
    media_files: list[str] = list(args.cli or [])
    # #50/#60: --url → ดาวน์โหลด YouTube/TikTok ก่อนแล้วจึงรัน pipeline (headless)
    if args.url:
        from .media.remote_media import default_download_dir, download_media

        try:
            ff, _ = cfg.resolved_ffmpeg()
        except AppError as e:
            print(f"FAIL: [{e.code}] {e.user_message_th}", file=sys.stderr)
            return 1
        dest = default_download_dir(cfg.output_dir)
        for u in args.url:
            try:
                media_files.append(str(download_media(u, dest, ffmpeg_path=ff,
                                                      with_video=args.with_video)))
            except AppError as e:
                print(f"FAIL {u}: [{e.code}] {e.user_message_th} {e.detail}", file=sys.stderr)
                rc = 1
    for f in media_files:
        try:
            result = run_pipeline(video_path=f, cfg=cfg, db=db, provider=provider)
            print(f"OK {result.output_md}")
        except AppError as e:
            print(f"FAIL {f}: [{e.code}] {e.user_message_th} {e.detail}", file=sys.stderr)
            rc = 1
        except Exception as e:
            log.exception("pipeline crashed")
            print(f"FAIL {f}: {e}", file=sys.stderr)
            rc = 1
    return rc


def _run_gui(log) -> int:
    from PySide6 import QtWidgets

    from .core.config import AppConfig
    from .ui.first_run import run_first_run_wizard
    from .ui.main_window import MainWindow

    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("VideoToMarkdownAI")
    from .ui.theme import apply_theme

    apply_theme(app)
    # global exception hook: ไม่ crash เงียบ, log + แสดง Thai message
    def hook(et, ev, tb):
        log.error("unhandled exception", exc_info=(et, ev, tb))
        QtWidgets.QMessageBox.critical(
            None, "ข้อผิดพลาด", f"เกิดข้อผิดพลาด:\n{ev}\nดูรายละเอียดใน log")
    except_hook = sys.excepthook
    sys.excepthook = lambda et, ev, tb: (hook(et, ev, tb), except_hook(et, ev, tb))

    # T503: first-run wizard (ข้ามได้ — cancel = ใช้ค่าเริ่มต้น)
    try:
        from .licensing import service

        if not service().status().active:
            from .ui.license_dialog import LicenseDialog

            LicenseDialog().exec()
        if service().status().active:
            run_first_run_wizard()
    except Exception:
        log.exception("first-run wizard crashed — continue with defaults")

    cfg = AppConfig.load()
    win = MainWindow(cfg)
    win.showMaximized()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
