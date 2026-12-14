"""ฟีเจอร์เครื่องมือ Markdown ในหน้า Completed (2026-12-14 — คำขอผู้ใช้).

ผู้ใช้: "อยากปรับปรุงหน้า completed ให้มีเครื่องมือในการแก้ไข markdown ต่างๆ
เช่น insert code, image, Image Base64, link, Collapsible, Highlight,
mermaid code และเครื่องมือในการอ่านให้อักษรใหญ่ เครื่องมือการค้นหา"

ครอบคลุม:
- renderer ระดับโมดูล `md_to_html()` (เทสต์ได้ไม่ต้องมี GUI): heading,
  bold, inline code, ==highlight==, fenced code, mermaid label,
  <details>/<summary> allowlist, <script> escape, videomd link (รองรับ
  ทั้ง `&t=` ดิบและ `&amp;t=` หลัง escape), ภาพ/ลิงก์ผ่าน allowlist
- `_safe_src()`: ปฏิเสธสคีมีอันตราย (javascript:/file:/videomd:/data:text)
  — ใช้ pattern สคีมี RFC ครอบคลุมกรณี colon เดียว (javascript:alert(1))
- UI: toolbar ปุ่มครบตามคำขอ, แทรก snippet (ห่อ selection / placeholder
  + select), ซูมฟอนต์, ค้นหา+ไฮไลต์ทุก match+ก่อนหน้า/ถัดไป,
  save มี confirm dialog (AC-18), Image Base64 มี bound ขนาดไฟล์,
  load_file ตั้ง baseUrl ให้ relative path resolve ตามโฟลเดอร์ .md
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtWidgets  # noqa: E402

from app.core.config import AppConfig  # noqa: E402
from app.ui import markdown_preview as mp  # noqa: E402
from app.ui.markdown_preview import PreviewPage, _safe_src, md_to_html  # noqa: E402

PNG_1PX = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
           b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
           b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
           b"\x0d\n\x2b\xb4\x00\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture
def qapp():
    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


@pytest.fixture
def page(qapp, tmp_path):
    cfg = AppConfig(output_dir=str(tmp_path / "out"))
    p = PreviewPage(cfg)
    yield p
    p.close()


# ---------------------------------------------------------------- renderer


def test_render_headings_bold_code_highlight():
    h = md_to_html("# หัว\n## รอง\n\n**หนา** `code` ==ไฮไลต์==\n- bullet")
    assert "<h1>หัว</h1>" in h
    assert "<h2>รอง</h2>" in h
    assert "<b>หนา</b>" in h
    assert "<code>code</code>" in h
    assert "<mark" in h and "ไฮไลต์" in h
    assert "&bull; bullet" in h


def test_render_fenced_code_and_mermaid_label():
    h = md_to_html("```python\nprint(1)\n```\n\n```mermaid\ngraph TD;\n```\n")
    assert "print(1)" in h and "<pre" in h
    assert "แผนภาพ Mermaid" in h  # mermaid → label + pre (ไม่เรนเดอร์แผนภาพ)


def test_render_details_allowlist_and_script_escaped():
    h = md_to_html("<details>\n<summary>คลิก</summary>ซ่อน\n</details>\n"
                   "<script>alert(1)</script>\n")
    assert "<details>" in h and "<summary>คลิก</summary>" in h
    assert "<script>" not in h and "&lt;script&gt;" in h


def test_render_videomd_link_raw_and_escaped_amp():
    raw = "[▶ 0:05 — t](videomd://open?id=abc123&t=5)"
    h1 = md_to_html(raw)
    assert 'href="videomd://open?id=abc123&amp;t=5"' in h1
    # ต้นทางเป็น &amp; มาแล้ว (เช่น คัดลอกมาจาก HTML) ก็ต้อง match เหมือนกัน
    h2 = md_to_html(raw.replace("&t=", "&amp;t="))
    assert 'href="videomd://open?id=abc123&amp;t=5"' in h2


def test_render_image_and_link_allowlist():
    h = md_to_html("![a](img/x.png) [b](https://ex.com) [c](javascript:alert(1))")
    assert 'src="img/x.png"' in h
    assert 'href="https://ex.com"' in h
    # javascript: ถูกปฏิเสธ → ไม่กลายเป็น href (เหลือเป็นข้อความธรรมดา ปลอดภัย)
    assert 'href="javascript:' not in h


@pytest.mark.parametrize("src,ok", [
    ("javascript:alert(1)", False),      # colon เดียว — ต้องจับด้วย pattern สคีมี
    ("file:///c:/x", False),
    ("videomd://x", False),
    ("data:text/html,x", False),
    ("https://a b", False),              # ช่องว่าง = attribute injection
    ('https://a"onload=1', False),
    ("img/a.png", True),                 # relative
    ("https://ex.com/x", True),
])
def test_safe_src_allowlist(src, ok):
    assert (_safe_src(src, image=False) is not None) is ok


def test_safe_src_data_image_only_for_images():
    assert _safe_src("data:image/png;base64,AAA", image=True) is not None
    assert _safe_src("data:image/png;base64,AAA", image=False) is None


# ---------------------------------------------------------------- toolbar UI


def test_toolbar_has_all_requested_tools(page):
    labels = [b.text() for b in (
        page.btn_ins_code, page.btn_ins_image, page.btn_ins_b64,
        page.btn_ins_link, page.btn_ins_details, page.btn_ins_highlight,
        page.btn_ins_mermaid, page.btn_zoom_out, page.btn_zoom_in,
        page.btn_find_prev, page.btn_find_next)]
    assert labels[:7] == ["Code", "Image", "Image Base64", "Link",
                          "Collapsible", "Highlight", "Mermaid"]
    assert labels[7:11] == ["A-", "A+", "ก่อนหน้า", "ถัดไป"]


def test_toolbar_panes_aligned_with_frames(page):
    """คำขอผู้ใช้ 2026-12-14: เครื่องมืออ่านต้องอยู่ข้างเฟรมอ่าน, เครื่องมือ
    แทรกอยู่ข้างเฟรมแก้ไข (เดิมเมนูสลับข้างกัน → ผู้ใช้: "มันแปลกครับ")"""
    # ปุ่มทุกตัว + เฟรม ต้องอยู่ใน pane container เดียวกัน
    assert page.btn_zoom_in.parent() is page.view.parent()
    assert page.search_edit.parent() is page.view.parent()
    assert page.btn_find_next.parent() is page.view.parent()
    assert page.btn_ins_code.parent() is page.editor.parent()
    assert page.btn_ins_mermaid.parent() is page.editor.parent()
    # คนละ pane ชัดเจน (ซ้ายอ่าน / ขวาแก้ไข)
    assert page.view.parent() is not page.editor.parent()


def test_insert_snippet_placeholder_selected_and_wrap_selection(page):
    # ไม่มี selection → แทรก placeholder + เลือกให้พิมพ์ทับ
    page.editor.setPlainText("")
    page.btn_ins_highlight.click()
    assert page.editor.toPlainText() == "==ข้อความ=="
    assert page.editor.textCursor().selectedText() == "ข้อความ"
    # มี selection → ห่อข้อความที่เลือก
    page.editor.setPlainText("hello")
    page.editor.selectAll()
    page.btn_ins_code.click()
    assert page.editor.toPlainText() == "```\nhello\n```\n"


def test_insert_mermaid_snippet(page):
    page.btn_ins_mermaid.click()
    t = page.editor.toPlainText()
    assert t.startswith("```mermaid") and "graph TD;" in t and t.endswith("```\n")


def test_zoom_in_out_reset(page):
    page._render("ทดสอบ")
    assert "font-size:12pt" in page.view.toHtml()
    page.btn_zoom_in.click()
    assert "font-size:14pt" in page.view.toHtml()
    page.btn_zoom_out.click()
    assert "font-size:12pt" in page.view.toHtml()
    page.btn_zoom_out.click()
    assert "font-size:11pt" in page.view.toHtml()
    page.btn_zoom_in.click()
    page.btn_zoom_reset.click()
    assert "font-size:12pt" in page.view.toHtml()


def test_search_highlights_all_matches_and_navigates(page):
    md = "คำแรก ตรงนี้\nบรรทัดสอง คำสาม\nคำสี่ ท้าย"
    page._render(md)
    page.search_edit.setText("คำ")
    assert page.find_label.text() == "1/3"  # คำแรก/คำสาม/คำสี่
    page.btn_find_next.click()
    assert page.find_label.text() == "2/3"
    page.btn_find_prev.click()
    assert page.find_label.text() == "1/3"
    page.btn_find_prev.click()  # วนกลับท้าย
    assert page.find_label.text() == "3/3"


def test_search_empty_clears_label(page):
    page._render("คำ คำ")
    page.search_edit.setText("คำ")
    page.search_edit.setText("")
    assert page.find_label.text() == ""


# ---------------------------------------------------------------- load/save/b64


def test_md_to_html_base_dir_resolves_existing_image(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "a.png").write_bytes(PNG_1PX)
    h = md_to_html("![x](img/a.png)", base_dir=tmp_path)
    assert 'src="file:' in h  # มีจริงบนดิสก์ → file URL เดิมเต็ม
    h2 = md_to_html("![x](img/missing.png)", base_dir=tmp_path)
    assert 'src="img/missing.png"' in h2  # ไม่มีบนดิสก์ → คง relative


def test_load_file_renders_relative_image_as_file_url(page, tmp_path):
    md = tmp_path / "sub" / "doc.md"
    (md.parent / "img").mkdir(parents=True)
    (md.parent / "img" / "a.png").write_bytes(PNG_1PX)
    md.write_text("# หัว\n\n![x](img/a.png)\n", encoding="utf-8")
    page.load_file(str(md))
    assert "หัว" in page.editor.toPlainText()
    assert 'src="file:' in page.view.toHtml()  # relative → file URL (show ภาพได้)
    assert page._dirty is False


def test_save_requires_confirm_and_writes_atomically(page, tmp_path, monkeypatch):
    md = tmp_path / "doc.md"
    md.write_text("ต้นฉบับ", encoding="utf-8")
    page.load_file(str(md))
    page.editor.setPlainText("แก้ไขแล้ว")  # → _dirty
    calls = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        staticmethod(lambda *a, **k: calls.append(a) or
                                     QtWidgets.QMessageBox.StandardButton.No))
    page._save()
    assert md.read_text(encoding="utf-8") == "ต้นฉบับ"  # No → ไม่เขียนทับ
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        staticmethod(lambda *a, **k: calls.append(a) or
                                     QtWidgets.QMessageBox.StandardButton.Yes))
    page._save()
    assert md.read_text(encoding="utf-8") == "แก้ไขแล้ว"
    assert page._dirty is False
    assert calls  # มี confirm dialog จริง (AC-18)


def test_insert_image_base64_size_bound(page, tmp_path, monkeypatch):
    img = tmp_path / "x.png"
    img.write_bytes(PNG_1PX)
    monkeypatch.setattr(mp, "_MAX_B64_BYTES", 10)  # จงใจให้เกิน
    warned = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning",
                        staticmethod(lambda *a, **k: warned.append(a)))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName",
                        lambda *a, **k: (str(img), ""))
    page._insert_image_base64()
    assert warned and page.editor.toPlainText() == ""  # เตือน + ไม่แทรก
    monkeypatch.setattr(mp, "_MAX_B64_BYTES", 10 * 1024 * 1024)
    page._insert_image_base64()
    t = page.editor.toPlainText()
    assert t.startswith("![x](data:image/png;base64,") and t.endswith(")")


def test_insert_image_relative_path(page, tmp_path, monkeypatch):
    md = tmp_path / "doc.md"
    md.write_text("x", encoding="utf-8")
    page.load_file(str(md))
    img = tmp_path / "img" / "shot.png"
    img.parent.mkdir()
    img.write_bytes(PNG_1PX)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName",
                        lambda *a, **k: (str(img), ""))
    page._insert_image()
    assert "![shot](img/shot.png)" in page.editor.toPlainText()
