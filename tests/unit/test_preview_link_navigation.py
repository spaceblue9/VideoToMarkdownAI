"""#55: clicking a video link opens the player, not a new browser document."""
import pytest
from PySide6 import QtCore, QtGui, QtWidgets

from app.ui.markdown_preview import PreviewPage


@pytest.mark.parametrize("player_result", [0, 4])
def test_video_anchor_keeps_preview_scroll_and_unsaved_editor(qtbot, cfg, tmp_path, monkeypatch, player_result):
    QtGui.QFontDatabase.addApplicationFont("C:/Windows/Fonts/tahoma.ttf")
    page = PreviewPage(cfg)
    qtbot.addWidget(page)
    page.resize(1100, 700)
    page.show()
    uri = "videomd://open?id=vid_demo&t=5"
    text = "\n\n".join([f"เนื้อหาท่อนที่ {i}" for i in range(35)])
    text += f"\n\n[▶ 00:00:05 — เปิดวิดีโอตรงนี้]({uri})\n\n" + "เนื้อหาหลังลิงก์\n\n" * 50
    source = tmp_path / "note.md"
    source.write_text(text, encoding="utf-8")
    page.load_file(str(source))
    page.editor.appendPlainText("ข้อความ draft ที่ยังไม่ได้บันทึก")
    qtbot.waitUntil(lambda: not page._render_timer.isActive(), timeout=2000)
    calls, warnings = [], []
    monkeypatch.setattr("app.player.open_url.handle_open_url",
                        lambda url, config, **kw: calls.append((url, kw)) or player_result)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", staticmethod(lambda *a: warnings.append(a)))
    cursor = page.view.document().find("เปิดวิดีโอตรงนี้")
    assert not cursor.isNull()
    cursor.setPosition(cursor.selectionStart() + 1)
    page.view.setTextCursor(cursor)
    page.view.ensureCursorVisible()
    QtWidgets.QApplication.processEvents()
    point = page.view.cursorRect(cursor).center()
    assert page.view.anchorAt(point) == uri
    before = page.view.toPlainText()
    before_scroll = page.view.verticalScrollBar().value()
    assert before_scroll > 0
    before_editor = page.editor.toPlainText()
    # Real mouse click is essential: emitting anchorClicked alone misses Qt's
    # default setSource navigation, which used to clear the preview after our handler.
    qtbot.mouseClick(page.view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=point)
    QtWidgets.QApplication.processEvents()
    assert len(calls) == 1
    assert calls[0] == (uri, {"gui": True})
    assert page.view.toPlainText() == before
    assert page.view.verticalScrollBar().value() == before_scroll
    assert page.editor.toPlainText() == before_editor
    assert page._dirty
    assert page.current_path == source
    assert source.read_text(encoding="utf-8") == text
    assert bool(warnings) == bool(player_result)
