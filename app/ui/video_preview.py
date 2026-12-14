"""Video preview panel (frame snapshot via ffmpeg) — Phase 4 จะขยาย; MVP แสดง poster frame."""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..core.config import AppConfig
from ..core.errors import FFmpegNotFound


class VideoPreview(QtWidgets.QWidget):
    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        lay = QtWidgets.QVBoxLayout(self)
        self.image = QtWidgets.QLabel("ยังไม่มีวิดีโอ")
        self.image.setAlignment(QtCore.Qt.AlignCenter)
        self.image.setMinimumHeight(180)
        lay.addWidget(self.image)

    def show_frame(self, video_path: str | Path, seconds: float = 0.0):
        """Grab a poster frame with ffmpeg into a temp png and display."""
        import subprocess
        import tempfile

        try:
            ff, _ = self.cfg.resolved_ffmpeg()
        except FFmpegNotFound as e:
            self.image.setText(e.user_message_th)
            return
        tmp = Path(tempfile.mkdtemp(prefix="videomd_frame_")) / "frame.png"
        cmd = [ff, "-y", "-v", "error", "-ss", f"{max(0.0, seconds):.3f}",
               "-i", str(video_path), "-frames:v", "1", str(tmp)]
        res = subprocess.run(cmd, capture_output=True, shell=False, timeout=60)
        if res.returncode != 0 or not tmp.exists():
            self.image.setText("ดึงภาพตัวอย่างไม่สำเร็จ")
            return
        pix = QtGui.QPixmap(str(tmp))
        if pix.isNull():
            self.image.setText("โหลดภาพไม่สำเร็จ")
            return
        scaled = pix.scaled(self.image.size(), QtCore.Qt.KeepAspectRatio,
                            QtCore.Qt.SmoothTransformation)
        self.image.setPixmap(scaled)
