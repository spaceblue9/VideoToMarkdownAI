"""Markdown preview — rendered view + raw editor + toolbar (แทรก/อ่าน).

เครื่องมือตามคำขอผู้ใช้ 2026-12-14:
- แทรก: code, image (relative path), image Base64, link, collapsible
  (<details>/<summary>), highlight (==...==), mermaid (แสดงเป็นโค้ด + label
  เพราะ QTextBrowser เรนเดอร์แผนภาพไม่ได้)
- อ่าน: ซูมฟอนต์ (A-/A/A+), ค้นหาพร้อมไฮไลต์ทุก match + ก่อนหน้า/ถัดไป
- renderer ใหม่ `md_to_html()` เป็นฟังก์ชันระดับโมดูล (เทสต์ได้ไม่ต้องมี GUI)
  รองรับ fenced code block, ==highlight==, <details> allowlist, ภาพ
  (relative/http/data:image), ลิงก์ http/relative + videomd แบบเดิม

ความปลอดภัย (ต่อตระกูล AC-18 / allowlist):
- escape HTML ก่อนเสมอ แล้วเปิดเฉพาะ tag allowlist ตรงตัว
  (<details>/<summary>) — HTML อื่น (เช่น <script>) stays escaped
- src/href ผ่าน allowlist สคีมี: http(s), relative, data:image/* (เฉพาะภาพ)
  — videomd/javascript/file/data-อื่น และค่าที่มี quote/ช่องว่าง ถูกปฏิเสธ
"""
from __future__ import annotations

import re
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..core.config import AppConfig
from . import theme

LINK_RE = re.compile(
    r"\[▶ ([0-9:?]+) — ([^\]]+)\]\(videomd://open\?id=([A-Za-z0-9_-]{1,80})&(?:amp;)*t=(\d+)\)")

_IMG_DATA_RE = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,", re.IGNORECASE)
_ZOOM_STEPS = [9, 10, 11, 12, 14, 16, 18, 20, 24, 28]
_MAX_B64_BYTES = 10 * 1024 * 1024  # กันไฟล์ .md บวมจนเปิดไม่ไหว

_CODE_STYLE = ("background:#F4F1FA;border-left:3px solid #8E7CC3;"
               "padding:8px 10px;white-space:pre-wrap")


def _escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")


def _safe_src(src: str, *, image: bool) -> str | None:
    """src/href ผ่าน allowlist → คืนค่าปลอดภัย; ไม่ใช่ → None.

    อนุญาต: http(s), relative (ไม่มีสคีมี), data:image/* (เฉพาะ image=True)
    ปฏิเสธ: สคีมีอื่นทั้งหมด (javascript/file/videomd/data-อื่น ฯลฯ — ตรวจด้วย
    pattern สคีมี RFC ไม่ใช่แค่ '://' เพราะ javascript: ใช้ colon เดียว)
    และค่าที่มี quote/ช่องว่าง (กัน attribute injection)
    """
    s = src.strip()
    if not s or '"' in s or "'" in s or any(c.isspace() for c in s):
        return None
    low = s.lower()
    if low.startswith(("http://", "https://")):
        return s
    if _SCHEME_RE.match(s):
        # มีสคีมีและไม่ใช่ http(s) → อนุญาตเฉพาะ data:image/* สำหรับภาพ
        if image and _IMG_DATA_RE.match(low):
            return s
        return None
    return s  # relative path


def _inline(esc: str, base_dir: Path | None = None) -> str:
    """inline markup บนบรรทัดที่ escape แล้ว — ลำดับสำคัญ videomd → ภาพ → ลิงก์.

    base_dir: ถ้าตั้งและ src เป็น relative path + ไฟล์มีจริง → เปลี่ยนเป็น
    file URL แบบเต็ม (QTextBrowser แสดงภาพจากดิสก์ได้; ย้าย .md ง่าย)
    """

    def videomd_repl(m):
        display, title, vid, t = m.groups()
        return (f'<a href="videomd://open?id={vid}&amp;t={t}" '
                f'style="color:#7C6BC0;font-weight:bold">▶ {display} — {title}</a>')

    def img_repl(m):
        alt, src = m.group(1), m.group(2)
        ok = _safe_src(src, image=True)
        if ok is None:
            return m.group(0)
        if base_dir is not None and not _SCHEME_RE.match(ok):
            resolved = (base_dir / ok).resolve()
            if resolved.exists():
                ok = QtCore.QUrl.fromLocalFile(str(resolved)).toString()
        return f'<img src="{ok}" alt="{alt}" style="max-width:100%">'

    def link_repl(m):
        text, url = m.group(1), m.group(2)
        ok = _safe_src(url, image=False)
        if ok is None:
            return m.group(0)
        return f'<a href="{ok}" style="color:#7C6BC0">{text}</a>'

    esc = LINK_RE.sub(videomd_repl, esc)
    esc = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", img_repl, esc)
    esc = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)", link_repl, esc)
    esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
    esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
    esc = re.sub(r"==([^=]+)==",
                 r'<mark style="background-color:#FFE9A8">\1</mark>', esc)
    return esc


def _code_block(content: str, lang: str) -> str:
    if lang.lower() == "mermaid":
        return (
            "<div style='border:1px solid #D8CFEA;background:#F7F4FC;"
            "padding:8px 12px;margin:6px 0'>"
            "<b style='color:#6B5A96'>แผนภาพ Mermaid</b> "
            "<span style='color:#8A8194'>(แสดงเป็นโค้ด — ตัวแสดงผลไม่เรนเดอร์แผนภาพ"
            " กรุณาคัดลอกไปเครื่องมือ Mermaid รองรับ)</span>"
            f"<pre style='{_CODE_STYLE}'>{content}</pre></div>"
        )
    return f"<pre style='{_CODE_STYLE}'>{content}</pre>"


def md_to_html(md_text: str, *, font_pt: int = 12,
               base_dir: Path | None = None) -> str:
    """Markdown (subset ปลอดภัย) → HTML สำหรับ QTextBrowser.

    รองรับ: heading, bullets, **bold**, `code`, ==highlight==,
    fenced code block (```lang; mermaid → label + pre), ภาพ ![]() ผ่าน
    allowlist, ลิงก์ []() ผ่าน allowlist + videomd:// แบบเดิม, <hr> จาก ---,
    และ HTML allowlist ตรงตัว: <details>/<summary> (+ปิด) — ที่เหลือ escape ทั้งหมด

    base_dir: โฟลเดอร์ของไฟล์ .md ที่แสดง (GUI ตั้งให้) — ภาพ relative ที่
    มีจริงบนดิสก์จะถูก resolve เป็น file URL เดิมเต็ม
    """
    out: list[str] = []
    in_fence = False
    fence_lang = ""
    buf: list[str] = []

    for line in md_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_fence:
                out.append(_code_block("\n".join(buf), fence_lang))
                in_fence = False
                buf = []
            else:
                in_fence = True
                fence_lang = stripped[3:].strip()
                buf = []
            continue
        if in_fence:
            buf.append(_escape(line))
            continue
        if stripped == "---":
            out.append("<hr>")
            continue
        esc = _escape(line)
        # HTML allowlist — เปิดเฉพาะ tag ตรงตัว (เผื่อผู้ใช้พิมพ์เอง)
        esc = esc.replace("&lt;details&gt;", "<details>")
        esc = esc.replace("&lt;/details&gt;", "</details>")
        esc = esc.replace("&lt;summary&gt;", "<summary>")
        esc = esc.replace("&lt;/summary&gt;", "</summary>")
        esc = _inline(esc, base_dir)
        if esc.startswith("### "):
            esc = "<h3>" + esc[4:] + "</h3>"
        elif esc.startswith("## "):
            esc = "<h2>" + esc[3:] + "</h2>"
        elif esc.startswith("# "):
            esc = "<h1>" + esc[2:] + "</h1>"
        elif esc.startswith("- "):
            esc = "&bull; " + esc[2:]
        out.append(esc)
    if in_fence:  # fence ไม่ปิด — ปิดให้ (แสดงเป็นโค้ด)
        out.append(_code_block("\n".join(buf), fence_lang))

    body = "<br>".join(out)
    body = re.sub(r"(</h[1-3]>)(?:<br>)+", r"\1", body)
    body = body.replace("<br><br><h", "<br><h")
    return (f"<html><head><style>h1,h2,h3 {{ color: {theme.HEAD}; margin-top: 14px; margin-bottom: 8px; }}"
            "</style></head><body style=\"font-family:'Leelawadee UI','Tahoma',sans-serif;"
            f"font-size:{font_pt}pt;color:{theme.TEXT}\">{body}</body></html>")


# --- PART2: PreviewPage UI ---


class PreviewPage(QtWidgets.QWidget):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.current_path: Path | None = None
        self._dirty = False
        self._loading = False
        self._zoom_i = _ZOOM_STEPS.index(12)
        self._find_hits: list[tuple[int, int]] = []
        self._find_i = -1

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)
        from .icons import decorate_buttons, icon

        heading = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("เอกสารของฉัน")
        title.setObjectName("documentTitle")
        heading.addWidget(title)
        heading.addStretch(1)
        lay.addLayout(heading)
        top = QtWidgets.QHBoxLayout()
        self.lbl = QtWidgets.QLabel("เลือกไฟล์ Markdown จากหน้า Queue หรือเปิดเอง")
        self.lbl.setObjectName("hint")
        self.lbl.setWordWrap(True)
        self.lbl.setMinimumWidth(0)
        self.lbl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        lay.addWidget(self.lbl)
        btn_open = QtWidgets.QPushButton("เปิดไฟล์ .md…")
        self.btn_save = QtWidgets.QPushButton("บันทึกการแก้ไข")
        self.btn_save.setToolTip("บันทึก Markdown — ยืนยันก่อนเขียนทับไฟล์เดิม")
        self.btn_save.setObjectName("primary")
        # A2: คัดลอก + Export (.txt / .html) — แบบ Meetily "Copy / Export"
        self.btn_copy = QtWidgets.QPushButton("คัดลอก")
        self.btn_copy.setToolTip("คัดลอกเนื้อหา Markdown ที่แก้ไขทั้งหมดไป clipboard")
        self.btn_export = QtWidgets.QPushButton("Export…")
        self.btn_export.setToolTip("บันทึกเป็น .txt หรือ .html (ไฟล์ .md เดิมไม่ถูกแตะ)")
        top.addWidget(btn_open)
        top.addWidget(self.btn_copy)
        top.addWidget(self.btn_export)
        top.addWidget(self.btn_save)
        top.addStretch(1)
        heading.addLayout(top)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setHandleWidth(10)

        # pane ซ้าย: อ่าน — เครื่องมืออ่าน (ซูม/ค้นหา) อยู่เหนือเฟรมอ่านข้างเดียวกัน
        view_pane = QtWidgets.QFrame()
        view_pane.setObjectName("paneCard")
        view_pane.setProperty("paperTone", "reader")
        vp = QtWidgets.QVBoxLayout(view_pane)
        vp.setContentsMargins(14, 12, 14, 14)
        vp.setSpacing(8)
        self.title_view = QtWidgets.QLabel("อ่าน (Preview)")
        self.title_view.setObjectName("paneTitle")
        vp.addWidget(self.title_view)
        vp.addLayout(self._build_view_tools())
        self.view = QtWidgets.QTextBrowser()
        # #55: anchorClicked opens the video via our validated handler. Qt must
        # not also setSource(videomd://...), which clears the current document.
        self.view.setOpenLinks(False)
        self.view.setOpenExternalLinks(False)
        self.view.anchorClicked.connect(self._on_link)
        vp.addWidget(self.view, 1)
        splitter.addWidget(view_pane)

        # pane ขวา: แก้ไข — เครื่องมือแทรกอยู่เหนือเฟรมแก้ไขข้างเดียวกัน
        edit_pane = QtWidgets.QFrame()
        edit_pane.setObjectName("paneCard")
        edit_pane.setProperty("paperTone", "editor")
        ep = QtWidgets.QVBoxLayout(edit_pane)
        ep.setContentsMargins(14, 12, 14, 14)
        ep.setSpacing(8)
        self.title_edit = QtWidgets.QLabel("แก้ไข (Markdown)")
        self.title_edit.setObjectName("paneTitle")
        ep.addWidget(self.title_edit)
        ep.addLayout(self._build_insert_tools())
        self.editor = QtWidgets.QPlainTextEdit()
        self.editor.setPlaceholderText("แก้ไข Markdown ได้ตรงนี้ — preview อัปเดตอัตโนมัติ (บันทึกมี dialog ยืนยันก่อนเขียนทับ)")
        ep.addWidget(self.editor, 1)
        splitter.addWidget(edit_pane)
        splitter.setSizes([6, 5])
        splitter.setChildrenCollapsible(False)

        # A1: แท็บ แบบ Meetily — "เอกสาร" (อ่าน/แก้ไข) + "Transcript" (ถอดเสียง)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("docTabs")
        self.tabs.addTab(splitter, "เอกสาร")
        ts_pane = QtWidgets.QFrame()
        ts_pane.setObjectName("paneCard")
        tp = QtWidgets.QVBoxLayout(ts_pane)
        tp.setContentsMargins(14, 12, 14, 14)
        tp.setSpacing(8)
        self.title_transcript = QtWidgets.QLabel("Transcript (ถอดเสียง)")
        self.title_transcript.setObjectName("paneTitle")
        tp.addWidget(self.title_transcript)
        self.transcript_hint = QtWidgets.QLabel(
            "เปิดไฟล์ .md ที่มีไฟล์ transcript ข้างๆ (ชื่อ <ชื่อไฟล์>.transcript.json)")
        self.transcript_hint.setObjectName("hint")
        self.transcript_hint.setWordWrap(True)
        tp.addWidget(self.transcript_hint)
        self.transcript_list = QtWidgets.QListWidget()
        self.transcript_list.setObjectName("transcriptList")
        self.transcript_list.setToolTip("คลิกแถวใดแถว → เปิดวิดีโอที่วินาทีนั้น (mpv)")
        tp.addWidget(self.transcript_list, 1)
        self.tabs.addTab(ts_pane, "Transcript")
        lay.addWidget(self.tabs, 1)

        btn_open.clicked.connect(self._choose_file)
        self.btn_save.clicked.connect(self._save)
        self.btn_copy.clicked.connect(self._copy_all)
        self.btn_export.clicked.connect(self._export_as)
        self.transcript_list.itemClicked.connect(self._on_transcript_clicked)
        # live preview (debounce 300ms) — ไม่ render ทุก keystroke
        self._render_timer = QtCore.QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(300)
        self._render_timer.timeout.connect(
            lambda: self._render(self.editor.toPlainText()))
        self.editor.textChanged.connect(self._on_text_changed)
        decorate_buttons(self)
        self.tabs.setTabIcon(0, icon("file"))
        self.tabs.setTabIcon(1, icon("mic"))

    def _toolbtn(self, text: str, tip: str) -> QtWidgets.QPushButton:
        from .icons import icon

        b = QtWidgets.QToolButton()
        b.setText(text)
        b.setAccessibleName(text)
        b.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonIconOnly)
        names = {"Code": "code", "Image": "image", "Image Base64": "file", "Link": "link",
                 "Collapsible": "queue", "Highlight": "edit", "Mermaid": "settings",
                 "ก่อนหน้า": "left", "ถัดไป": "right", "A-": "zoom_out", "A+": "zoom_in"}
        b.setIcon(icon(names.get(text, "file")))
        b.setIconSize(QtCore.QSize(18, 18))
        b.setFixedSize(34, 32)
        if text == "A":
            b.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        b.setObjectName("toolbtn")
        b.setToolTip(tip)
        return b

    def _build_insert_tools(self):
        """แถวเครื่องมือแทรก — อยู่เหนือเฟรมแก้ไข (ข้างเดียวกัน)."""
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(6)
        self.btn_ins_code = self._toolbtn("Code", "แทรก code block (``` ... ```)")
        self.btn_ins_image = self._toolbtn("Image", "แทรกภาพจากไฟล์ (relative path)")
        self.btn_ins_b64 = self._toolbtn("Image Base64", "ฝังภาพลงไฟล์ .md โดยตรง (data URI, bound 10 MB)")
        self.btn_ins_link = self._toolbtn("Link", "แทรกลิงก์ [ข้อความ](URL)")
        self.btn_ins_details = self._toolbtn("Collapsible", "แทรกบล็อกย่อ-ขยาย <details>/<summary>")
        self.btn_ins_highlight = self._toolbtn("Highlight", "ไฮไลต์ข้อความ ==...==")
        self.btn_ins_mermaid = self._toolbtn("Mermaid", "แทรกแผนภาพ mermaid (แสดงเป็นโค้ด)")
        for b in (self.btn_ins_code, self.btn_ins_image, self.btn_ins_b64,
                  self.btn_ins_link, self.btn_ins_details, self.btn_ins_highlight,
                  self.btn_ins_mermaid):
            bar.addWidget(b)
        bar.addStretch(1)
        self.btn_ins_code.clicked.connect(lambda: self._insert_snippet("```\n", "\n```\n", "โค้ด"))
        self.btn_ins_image.clicked.connect(self._insert_image)
        self.btn_ins_b64.clicked.connect(self._insert_image_base64)
        self.btn_ins_link.clicked.connect(self._insert_link)
        self.btn_ins_details.clicked.connect(lambda: self._insert_snippet(
            "<details>\n<summary>คลิกเพื่อดูรายละเอียด</summary>\n\n",
            "\n\n</details>", "เนื้อหาในนี้ซ่อนไว้"))
        self.btn_ins_highlight.clicked.connect(
            lambda: self._insert_snippet("==", "==", "ข้อความ"))
        self.btn_ins_mermaid.clicked.connect(lambda: self._insert_snippet(
            "```mermaid\n", "\n```\n",
            "graph TD;\n    A[เริ่ม] --> B{จุดตัดสินใจ};\n    B -->|ผ่าน| C[จบ];"))
        return bar

    def _build_view_tools(self):
        """แถวเครื่องมืออ่าน — อยู่เหนือเฟรมอ่าน (ข้างเดียวกัน): ซูม + ค้นหา."""
        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(6)
        self.btn_zoom_out = self._toolbtn("A-", "ลดขนาดตัวอักษร")
        self.btn_zoom_reset = self._toolbtn("A", "ขนาดตัวอักษรปกติ (12pt)")
        self.btn_zoom_in = self._toolbtn("A+", "เพิ่มขนาดตัวอักษร")

        self.btn_zoom_out.clicked.connect(lambda: self._zoom(-1))
        self.btn_zoom_in.clicked.connect(lambda: self._zoom(+1))
        self.btn_zoom_reset.clicked.connect(self._zoom_reset)
        self.search_edit = QtWidgets.QLineEdit()
        self.search_edit.setPlaceholderText("ค้นหาในเอกสาร… (ไฮไลต์ทุกจุด)")
        self.search_edit.setObjectName("searchEdit")
        self.btn_find_prev = self._toolbtn("ก่อนหน้า", "ผลค้นหาก่อนหน้า")
        self.btn_find_next = self._toolbtn("ถัดไป", "ผลค้นหาถัดไป")
        self.find_label = QtWidgets.QLabel("")
        self.find_label.setObjectName("hint")
        self.search_edit.setPlaceholderText("ค้นหาในเอกสาร…")
        self.search_edit.setClearButtonEnabled(True)
        bar.addWidget(self.search_edit, 1)
        bar.addWidget(self.find_label)
        bar.addWidget(self.btn_find_prev)
        bar.addWidget(self.btn_find_next)
        for button in (self.btn_zoom_out, self.btn_zoom_reset, self.btn_zoom_in):
            bar.addWidget(button)
        self.search_edit.textChanged.connect(self._search_changed)
        self.btn_find_next.clicked.connect(self._find_next)
        self.btn_find_prev.clicked.connect(self._find_prev)
        return bar

    # --- PART3: methods ---

    def load_file(self, path: str):
        p = Path(path)
        if not p.exists():
            QtWidgets.QMessageBox.warning(self, "Preview", f"ไม่พบไฟล์: {p}")
            return
        text = p.read_text(encoding="utf-8")
        self.current_path = p
        self._loading = True
        self.editor.setPlainText(text)
        self._loading = False
        self._dirty = False
        self.title_edit.setText("แก้ไข (Markdown)")
        self.lbl.setText(p.name)
        self.lbl.setToolTip(str(p))
        self.tabs.setCurrentIndex(0)
        self._render(text)
        self._load_transcript(p)

    # --- A1: แท็บ Transcript (sidecar <stem>.transcript.json ข้าง .md) ---
    def _load_transcript(self, md_path: Path):
        import json

        self.transcript_list.clear()
        self._transcript_video_id = None
        sidecar = md_path.parent / f"{md_path.stem}.transcript.json"
        if not sidecar.exists():
            self.title_transcript.setText("Transcript (ถอดเสียง)")
            self.transcript_hint.setText(
                f"ไม่พบไฟล์ transcript ของเอกสารนี้ ({sidecar.name}) — "
                "รันงานใหม่ (Re-run) เพื่อสร้าง sidecar")
            return
        try:
            data = json.loads(sidecar.read_text(encoding="utf-8"))
            segments = data.get("segments", [])
        except (OSError, ValueError, KeyError) as e:
            self.transcript_hint.setText(f"อ่าน transcript ไม่สำเร็จ: {e}")
            return
        from ..core.models import format_timestamp

        self._transcript_video_id = str(data.get("video_id") or "")
        for s in segments:
            try:
                start = float(s["start"])
                text = str(s["text"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            if not text:
                continue
            item = QtWidgets.QListWidgetItem(f"{format_timestamp(start)}   {text}")
            item.setData(QtCore.Qt.ItemDataRole.UserRole, start)
            item.setToolTip("คลิก → เปิดวิดีโอที่วินาทีนี้")
            self.transcript_list.addItem(item)
        self.title_transcript.setText(f"Transcript (ถอดเสียง) — {len(segments)} ท่อน")
        self.transcript_hint.setText(
            "คลิกแถวเพื่อเปิดวิดีโอที่วินาทีนั้น (ต้องใช้ videomd:// ลงทะเบียน — ดูหน้า About)")

    @QtCore.Slot(object)
    def _on_transcript_clicked(self, item):
        start = item.data(QtCore.Qt.ItemDataRole.UserRole)
        vid = getattr(self, "_transcript_video_id", None)
        if start is None or not vid:
            QtWidgets.QMessageBox.warning(
                self, "Transcript",
                "เปิดวิดีโอไม่ได้ — ไม่พบบันทึก video_id ในไฟล์ transcript")
            return
        from ..player.open_url import handle_open_url

        rc = handle_open_url(f"videomd://open?id={vid}&t={int(start)}", self.cfg, gui=True)
        if rc != 0:
            QtWidgets.QMessageBox.warning(
                self, "เปิดวิดีโอ", f"เปิดไม่สำเร็จ (code {rc}) — ตรวจการลงทะเบียน videomd:// ในหน้า About")

    def _render(self, md_text: str):
        # base_dir = โฟลเดอร์ของ .md ที่เปิด → ภาพ relative resolve เป็น file URL
        base = self.current_path.parent if self.current_path else None
        self.view.setHtml(md_to_html(md_text, font_pt=_ZOOM_STEPS[self._zoom_i],
                                     base_dir=base))

    def _on_text_changed(self):
        if self._loading:
            return  # โหลดจากไฟล์ — ไม่ใช่การแก้ไขของผู้ใช้
        self._dirty = True
        self.title_edit.setText("แก้ไข (Markdown) — ยังไม่ได้บันทึก")
        self._render_timer.start()

    def _on_link(self, url):
        from ..player.open_url import handle_open_url

        uri = url.toString()
        rc = handle_open_url(uri, self.cfg, gui=True)
        if rc != 0:
            QtWidgets.QMessageBox.warning(self, "เปิดวิดีโอ", f"เปิดไม่สำเร็จ (code {rc})")

    def _choose_file(self):
        f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "เปิด Markdown", "", "Markdown (*.md)")
        if f:
            self.load_file(f)

    # --- แทรกเครื่องมือ (insert snippets ที่ตำแหน่งเคอร์เซอร์ใน editor) ---
    def _insert_snippet(self, before: str, after: str, placeholder: str = ""):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        """แทรก snippet; ถ้ามีข้อความถูกเลือก → ห่อด้วย snippet;
        ถ้าไม่มี →แทรก placeholder แล้วเลือกไว้ให้พิมพ์ทับได้เลย."""
        cur = self.editor.textCursor()
        sel = cur.selectedText().replace("\u2029", "\n")
        content = sel if sel else placeholder
        start = cur.position()
        cur.insertText(before + content + after)
        if placeholder and not sel:
            sel_start = start + len(before)
            c2 = self.editor.textCursor()
            c2.setPosition(sel_start)
            c2.setPosition(sel_start + len(placeholder),
                          QtGui.QTextCursor.MoveMode.KeepAnchor)
            self.editor.setTextCursor(c2)
        self.editor.setFocus()

    def _insert_image(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        f, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "เลือกไฟล์ภาพ", "", "Image (*.png *.jpg *.jpeg *.gif *.webp)")
        if not f:
            return
        p = Path(f)
        ref = self._relative_ref(p)
        cur = self.editor.textCursor()
        cur.insertText(f"![{p.stem}]({ref})")
        self.editor.setFocus()

    def _relative_ref(self, p: Path) -> str:
        """relative path เทียบกับโฟลเดอร์ของ .md ที่เปิดอยู่ (ถ้าคำนวณได้)."""
        import os
        try:
            base = self.current_path.parent if self.current_path else Path.cwd()
            rel = os.path.relpath(p, base)
            return Path(rel).as_posix()
        except (ValueError, OSError):
            return p.as_posix()

    def _insert_image_base64(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        f, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "เลือกไฟล์ภาพ (embed Base64)", "", "Image (*.png *.jpg *.jpeg *.gif *.webp)")
        if not f:
            return
        p = Path(f)
        try:
            size = p.stat().st_size
        except OSError:
            return
        if size > _MAX_B64_BYTES:
            QtWidgets.QMessageBox.warning(
                self, "Image Base64",
                f"ไฟล์ใหญ่เกิน {(_MAX_B64_BYTES // (1024 * 1024))} MB — "
                "ไฟล์ .md จะใหญ่เกินไป กรุณาย่อภาพก่อน")
            return
        import base64

        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".gif": "image/gif", ".webp": "image/webp"}.get(p.suffix.lower())
        if mime is None:
            QtWidgets.QMessageBox.warning(self, "Image Base64", "ชนิดไฟล์ไม่รองรับ")
            return
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        cur = self.editor.textCursor()
        cur.insertText(f"![{p.stem}](data:{mime};base64,{b64})")
        self.editor.setFocus()

    def _insert_link(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        url, ok = QtWidgets.QInputDialog.getText(self, "แทรกลิงก์", "URL:")
        if not ok or not url.strip():
            return
        label, ok2 = QtWidgets.QInputDialog.getText(
            self, "แทรกลิงก์", "ข้อความที่แสดง (ว่าง = ใช้ URL):", url.strip())
        if not ok2:
            return
        text = label.strip() or url.strip()
        self._insert_snippet(f"[{text}](", ")")

    # --- เครื่องมืออ่าน: ซูมฟอนต์ ---
    def _zoom(self, delta: int):
        self._zoom_i = max(0, min(len(_ZOOM_STEPS) - 1, self._zoom_i + delta))
        self._render(self.editor.toPlainText())

    def _zoom_reset(self):
        self._zoom_i = _ZOOM_STEPS.index(12)
        self._render(self.editor.toPlainText())

    # --- เครื่องมืออ่าน: ค้นหา (ไฮไลต์ทุก match + ก่อนหน้า/ถัดไป) ---
    def _search_changed(self):
        self._find_hits = []
        self.view.setExtraSelections([])
        needle = self.search_edit.text()
        if not needle:
            self.find_label.setText("")
            return
        plain = self.view.toPlainText()
        low = plain.lower()
        n = needle.lower()
        idx = low.find(n)
        while idx != -1 and len(self._find_hits) < 2000:
            self._find_hits.append((idx, idx + len(n)))
            idx = low.find(n, idx + 1)
        extra = []
        for s, e in self._find_hits:
            sel = QtWidgets.QTextEdit.ExtraSelection()
            fmt = QtGui.QTextCharFormat()
            fmt.setBackground(QtGui.QColor("#FFE08A"))
            sel.format = fmt
            c = QtGui.QTextCursor(self.view.document())
            c.setPosition(s)
            c.setPosition(e, QtGui.QTextCursor.MoveMode.KeepAnchor)
            sel.cursor = c
            extra.append(sel)
        self.view.setExtraSelections(extra)
        self._find_i = 0 if extra else -1
        if extra:
            self._goto_hit(0)
        self._update_find_label()

    def _update_find_label(self):
        needle = self.search_edit.text()
        if not needle:
            self.find_label.setText("")
        elif not self._find_hits:
            self.find_label.setText("ไม่พบ")
        else:
            self.find_label.setText(f"{self._find_i + 1}/{len(self._find_hits)}")

    def _goto_hit(self, i: int):
        s, e = self._find_hits[i]
        c = QtGui.QTextCursor(self.view.document())
        c.setPosition(s)
        c.setPosition(e, QtGui.QTextCursor.MoveMode.KeepAnchor)
        self.view.setTextCursor(c)
        self.view.ensureCursorVisible()
        self._update_find_label()

    def _find_next(self):
        if not self._find_hits:
            return
        self._find_i = (self._find_i + 1) % len(self._find_hits)
        self._goto_hit(self._find_i)

    def _find_prev(self):
        if not self._find_hits:
            return
        self._find_i = (self._find_i - 1) % len(self._find_hits)
        self._goto_hit(self._find_i)

    # --- บันทึก ---
    def _save(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        if not self.current_path:
            return
        if self._dirty:
            rc = QtWidgets.QMessageBox.question(
                self, "บันทึก", f"เขียนทับไฟล์เดิม?\n{self.current_path}\n"
                "(AC-18: ไม่เขียนทับเงียบๆ — ต้องยืนยัน)")
            if rc != QtWidgets.QMessageBox.Yes:
                return
        import os
        import tempfile

        fd, tmp = tempfile.mkstemp(dir=str(self.current_path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.editor.toPlainText())
        os.replace(tmp, self.current_path)
        self._dirty = False
        self.title_edit.setText("แก้ไข (Markdown)")
        self.lbl.setText(f"บันทึกแล้ว: {self.current_path}")

    # --- A2: คัดลอก + Export (.txt / .html) — ไฟล์ .md เดิมไม่ถูกแตะ ---
    def _copy_all(self):
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.clipboard().setText(self.editor.toPlainText())
            self.lbl.setText("คัดลอกเนื้อหาแล้ว (ใน clipboard)")

    def _export_as(self):
        text = self.editor.toPlainText()
        stem = self.current_path.stem if self.current_path else "document"
        path, _flt = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export เอกสาร", f"{stem}.txt",
            "Plain Text (*.txt);;HTML (*.html)")
        if not path:
            return
        p = Path(path)
        if p.suffix.lower() == ".html":
            body = md_to_html(text, font_pt=_ZOOM_STEPS[self._zoom_i],
                              base_dir=self.current_path.parent if self.current_path else None)
            p.write_text(body, encoding="utf-8", newline="\n")
        else:
            if p.suffix == "":
                p = p.with_suffix(".txt")
            p.write_text(text, encoding="utf-8", newline="\n")
        self.lbl.setText(f"Export แล้ว: {p}")


