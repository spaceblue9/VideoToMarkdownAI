"""Open-url handler: --open-url "videomd://open?id=...&t=..." -> validate -> resolve -> play.

Exit codes: 0 ok; 2 invalid uri; 3 video not found; 4 player problem.
GUI mode shows relink dialog when available; headless prints instructions.
"""
from __future__ import annotations

import sys
import time

from ..core.config import AppConfig
from ..core.errors import AppError, PlayerNotFound, VideoNotFound
from ..core.models import VIDEO_ID_RE
from ..storage.db import Database
from . import mpv_adapter
from .protocol_handler import InvalidProtocolUri, parse_uri
from .video_resolver import VideoResolver

_throttle_last = 0.0
THROTTLE_SECONDS = 1.0


def handle_open_url(uri: str, cfg: AppConfig | None = None, *, gui: bool = True) -> int:
    global _throttle_last
    try:
        parsed = parse_uri(uri)
    except InvalidProtocolUri as e:
        print(f"videomd: URI ถูกปฏิเสธ ({e})", file=sys.stderr)
        return 2
    if not VIDEO_ID_RE.match(parsed.video_id):
        return 2

    # throttle rapid repeated clicks (single-instance behavior at UI level)
    now = time.monotonic()
    if now - _throttle_last < THROTTLE_SECONDS:
        return 0
    _throttle_last = now

    cfg = cfg or AppConfig.load()
    db = Database()
    try:
        resolved = VideoResolver(db).resolve(parsed.video_id)
    except VideoNotFound as e:
        print(f"videomd: {e.user_message_th}", file=sys.stderr)
        if gui:
            _show_relink_dialog(parsed, cfg, db)
        return 3

    if not resolved.exists:
        print(f"videomd: ไม่พบไฟล์ {resolved.file_path} — ต้อง relink", file=sys.stderr)
        if gui:
            _show_relink_dialog(parsed, cfg, db, resolved)
        return 3

    try:
        mpv_adapter.open_at(resolved.file_path, parsed.seconds, player_configured=cfg.player_path)
        return 0
    except PlayerNotFound as e:
        print(f"videomd: {e.user_message_th}", file=sys.stderr)
        return 4


def _show_relink_dialog(parsed, cfg, db, resolved=None) -> None:
    """Minimal relink UI; falls back to console instructions if Qt unavailable."""
    try:
        from PySide6 import QtWidgets

        QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        dlg = _RelinkDialog(parsed, cfg, db, resolved)
        dlg.exec()
    except Exception:
        print(
            "videomd: กรุณาเปิดแอป Video to Markdown AI แล้วใช้เมนู Relink "
            f"สำหรับ video_id={parsed.video_id}",
            file=sys.stderr,
        )


class _RelinkDialog:  # pragma: no cover — UI path, tested manually (T202)
    def __init__(self, parsed, cfg, db, resolved=None):
        try:
            from PySide6 import QtWidgets

            self._widgets = QtWidgets
        except ImportError:
            return
        from ..storage.video_repository import VideoRepository

        self._db = db
        self._VideoRepo = VideoRepository
        W = self._widgets
        dlg = W.QDialog()
        dlg.setWindowTitle("Relink วิดีโอ")
        layout = W.QVBoxLayout(dlg)
        layout.addWidget(W.QLabel(
            f"ไม่พบไฟล์ที่ map กับ video_id={parsed.video_id}\n"
            "เลือกไฟล์วิดีโอ/เสียงตัวจริงเพื่อเชื่อมกลับ (ต้องยืนยันก่อนเสมอ)"
        ))
        btn = W.QPushButton("เลือกไฟล์…")
        path_label = W.QLabel(resolved.file_path.name if resolved else "")
        state = {"path": ""}

        def choose():
            from ..media.formats import SUPPORT_FILTER

            f, _ = W.QFileDialog.getOpenFileName(dlg, "เลือกไฟล์วิดีโอ/เสียง", "",
                                                 SUPPORT_FILTER)
            if f:
                state["path"] = f
                path_label.setText(f)

        btn.clicked.connect(choose)
        layout.addWidget(btn)
        layout.addWidget(path_label)

        def confirm():
            if not state["path"]:
                return
            try:
                repo = self._VideoRepo(self._db)
                repo.relink(parsed.video_id, state["path"])
                dlg.accept()
            except Exception as e:
                W.QMessageBox.critical(dlg, "Relink ล้มเหลว", str(e))

        ok = W.QPushButton("เชื่อมไฟล์")
        ok.clicked.connect(confirm)
        layout.addWidget(ok)
        dlg.exec()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] != "--open-url" or len(argv) < 2:
        print('usage: --open-url "videomd://open?id=<id>&t=<seconds>"', file=sys.stderr)
        return 2
    try:
        return handle_open_url(argv[1])
    except AppError as e:
        print(f"videomd: {e.user_message_th}", file=sys.stderr)
        return 4
