"""Generate isolated offscreen screenshots and queue refresh measurements.

Run with the project Python: python -m scripts.review_ui [--compare-head]
No provider calls, recording, real config changes, or registry writes.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import tempfile
import time
import types
from pathlib import Path


def measure(page, app):
    from unittest.mock import patch

    from PySide6 import QtWidgets

    page._timer.stop()
    page.refresh()
    app.processEvents()
    created = 0
    original = QtWidgets.QProgressBar

    def counted(*args, **kwargs):
        nonlocal created
        created += 1
        return original(*args, **kwargs)

    samples = []
    with patch.object(QtWidgets, "QProgressBar", counted):
        for _ in range(10):
            start = time.perf_counter()
            page.refresh()
            app.processEvents()
            samples.append((time.perf_counter() - start) * 1000)
    return {"median_refresh_ms": round(statistics.median(samples), 2),
            "new_progress_bars_in_10_refreshes": created}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare-head", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output or root / "docs" / "screenshots"
    output.mkdir(parents=True, exist_ok=True)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    with tempfile.TemporaryDirectory(prefix="videomd-ui-") as isolated:
        os.environ["LOCALAPPDATA"] = isolated
        from PySide6 import QtGui, QtWidgets

        from app.core.config import AppConfig, ProviderConfig
        from app.storage.video_repository import VideoRepository
        from app.ui.main_window import MainWindow
        from app.ui.theme import apply_font_scale, apply_theme

        app = QtWidgets.QApplication([])
        # The Windows offscreen plugin has no system font database by default.
        font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for font in ("segoeui.ttf", "segoeuib.ttf", "tahoma.ttf", "tahomabd.ttf"):
            if (font_dir / font).exists():
                QtGui.QFontDatabase.addApplicationFont(str(font_dir / font))
        if not QtGui.QFontDatabase.families():
            raise RuntimeError("No fonts available for visual review")
        apply_theme(app)
        cfg = AppConfig(output_dir=str(Path(isolated) / "summaries"),
                        provider=ProviderConfig(provider_id="mock", model_id="UI demo (offline)"))
        window = MainWindow(cfg)
        window.queue_page._timer.stop()
        for name in ("meeting.wav", "lesson.mp4", "interview.mp3"):
            path = Path(isolated) / name
            path.write_bytes(b"synthetic media for UI review")
            window.import_page.pending.append(path)
        window.import_page._sync_pending()
        demo = Path(isolated) / "สรุปการประชุม — วางแผนงานสัปดาห์นี้.md"
        demo.write_text("# เปลี่ยนบทสนทนา ให้เป็นความรู้\n\nสรุปประเด็นสำคัญ พร้อมนำไปใช้งานต่อได้ทันที\n\n## ภาพรวมการประชุม\n\nทีมทบทวนความคืบหน้าและกำหนดสิ่งที่จะทำต่อในสัปดาห์นี้ โดยให้ความสำคัญกับความสะดวกของผู้ใช้\n\n## ประเด็นสำคัญ\n\n- ออกแบบหน้าจอให้ค้นหาสิ่งที่ต้องการได้ง่าย\n- แบ่งงานเป็นขั้นตอน พร้อมระบุผู้รับผิดชอบ\n- ตรวจผลลัพธ์ก่อนส่งมอบทุกครั้ง\n\n## ขั้นตอนถัดไป\n\nจัดทำตัวอย่าง ทบทวนร่วมกัน และนำข้อเสนอแนะมาปรับปรุง\n", encoding="utf-8")
        window.preview_page.load_file(str(demo))
        page = window.queue_page
        video = VideoRepository(page.db).register(window.import_page.pending[0])
        for index in range(300):
            job = page.jobs.create(video.video_id, provider_id="ollama", model_id="demo")
            state = ("transcribing", "queued", "completed", "failed")[index % 4]
            page.jobs.set_state(job.job_id, state, (0.42 if state == "transcribing" else 1 if state == "completed" else 0),
                                error_message="Example: check provider in Settings" if state == "failed" else None)
        page.refresh()
        result = {"rows": 300, "refreshes": 10, "current": measure(page, app),
                  "page_minimum_widths": {window.nav.item(i).text(): window.stack.widget(i).minimumSizeHint().width()
                                          for i in range(window.stack.count())}}
        if args.compare_head:
            baseline_source = subprocess.run(
                ["git", "show", "HEAD:app/ui/queue_view.py"], cwd=root,
                capture_output=True, text=True, encoding="utf-8", check=True).stdout
            module = types.ModuleType("app.ui._baseline_queue")
            exec(compile(baseline_source, "baseline_queue.py", "exec"), module.__dict__)
            baseline = module.QueuePage(cfg)
            result["baseline_head"] = measure(baseline, app)
            baseline.close()
            baseline.db.close()
        for scale in (0.8, 0.9, 1.0, 1.5):
            apply_font_scale(app, scale)
            for name, target in (("import", window.import_page), ("queue", page),
                                 ("preview", window.preview_page)):
                window.nav.setCurrentRow(window.stack.indexOf(target))
                window.resize(1200, 860 if scale > 1 else 760)
                window.show()
                app.processEvents()
                filename = f"{name}-{scale:g}.png"
                window.grab().save(str(output / filename))
                result[filename] = {"width": window.width(), "height": window.height(),
                                    "minimum_width": window.minimumSizeHint().width()}
            window.nav.setCurrentRow(window.stack.indexOf(window.import_page))
            window.import_page.source_tabs.setCurrentIndex(1)
            app.processEvents()
            window.grab().save(str(output / f"import-youtube-{scale:g}.png"))
            window.import_page.source_tabs.setCurrentIndex(0)
            window.nav.setCurrentRow(window.stack.indexOf(window.preview_page))
            window.btn_sidebar.setChecked(False)
            app.processEvents()
            window.grab().save(str(output / f"preview-focus-{scale:g}.png"))
            result[f"preview-focus-{scale:g}"] = {"sidebar_hidden": window.sidebar.isHidden(),
                                                   "toggle_visible": window.btn_sidebar.isVisible()}
            window.btn_sidebar.setChecked(True)
        window.close()
        window.import_page.db.close()
        page.db.close()
        (output / "review-metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
