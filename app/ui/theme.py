"""Pastel theme — palette + global QSS (applied once on QApplication).

กติกา: สีทั้งหมดนิยามที่นี่ที่เดียว; page ต่าง ๆ ใช้แค่ objectName
("#primary", "#danger", "#card", "#h1"…) ตาม stylesheet ด้านล่าง
"""
from __future__ import annotations

# --- palette (pastel: lavender / lilac / soft blue) -----------------------
BG = "#F6F4FB"          # พื้นหน้าต่าง
PANEL = "#EFEAF7"       # sidebar / statusbar
CARD = "#FFFFFF"        # การ์ด/ตาราง/อินพุต
CARD_BORDER = "#E7E1F3"
BORDER = "#D5CBE8"      # ขอบอินพุต
ACCENT = "#8E7CC3"      # ปุ่มหลัก / จุดเด่น
ACCENT_HOVER = "#7E6BB5"
ACCENT_PRESSED = "#6F5CA8"
ACCENT_SOFT = "#DCD0F0"  # highlight item / selection
TEXT = "#3F3654"
TEXT_MUTED = "#7D7396"
HEAD = "#37295C"
OK = "#2E7D5F"
ERR = "#B4485D"
RUN = "#3E6FB8"

FONT_FAMILY = "Segoe UI"  # glyph ไทย fallback อัตโนมัติ (Leelawadee UI/Tahoma)
BASE_FONT_PT = 11.0       # ขนาดพื้นฐาน — ui_font_scale คูณเข้า (A4: ผู้ใช้เลือกขนาดฟอนต์ได้)


def _scaled_pt(scale: float) -> float:
    return max(9.0, min(24.0, BASE_FONT_PT * max(0.75, min(2.0, float(scale)))))


def apply_font_scale(app, scale: float) -> None:
    """ตั้งขนาดฟอนต์ทั้งแอปจาก ui_font_scale (เรียกจาก Settings — มีผลทันที).

    บั๊ก #38: การตั้ง font บน QApplication อย่างเดียว**ไม่พอ** — QSS กติกา
    ``* { font-family }`` บังคับให้ทุก widget resolve ฟอนต์จาก stylesheet ล้วน
    และ properties ที่ไม่ระบุใน QSS (รวมขนาด) ตกกลับ default 9pt ไม่สืบทอดจาก
    QApplication → วิธีที่ได้ผลจริงคือฝัง ``font-size`` ใน QSS เอง (re-apply
    stylesheet) + ตั้ง font ของ QApplication ไว้ให้ widget ที่ไม่โดน QSS match
    """
    pt = _scaled_pt(scale)
    f = app.font()
    f.setPointSizeF(pt)
    app.setFont(f)
    app.setStyleSheet(app_stylesheet(scale))


def app_stylesheet(scale: float = 1.0) -> str:
    pt = _scaled_pt(scale)
    return f"""
* {{ font-family: "{FONT_FAMILY}", "Leelawadee UI", "Tahoma", sans-serif;
     font-size: {pt:g}pt; }}

QWidget {{ background: {BG}; color: {TEXT}; }}
QMainWindow::separator, QSplitter::handle {{ background: transparent; width: 6px; height: 6px; }}

/* ---------- sidebar ---------- */
#sidepanel {{ background: {PANEL}; border-right: 1px solid #E2DBF0; }}
QLabel#brandTitle {{ font-size: 15px; font-weight: 700; color: {HEAD}; }}
QLabel#brandSub {{ font-size: 11px; color: {TEXT_MUTED}; }}
QListWidget#sidenav {{ background: transparent; border: none; outline: none; }}
QListWidget#sidenav::item {{
    padding: 11px 16px; margin: 3px 10px; border-radius: 10px;
    color: #5A4E78; background: transparent;
}}
QListWidget#sidenav::item:hover {{ background: #E6DEF5; }}
QListWidget#sidenav::item:selected {{
    background: {ACCENT_SOFT}; color: {HEAD}; font-weight: 600;
}}

/* ---------- content ---------- */
QStackedWidget {{ background: #FCFBFE; }}
QLabel#h1 {{ font-size: 21px; font-weight: 700; color: {HEAD}; }}
QLabel#h2 {{ font-size: 16px; font-weight: 700; color: #4A3B72; }}
QLabel#hint {{ color: {TEXT_MUTED}; }}
QLabel#devName {{ font-size: 14px; font-weight: 700; color: {HEAD}; }}

QFrame#card {{
    background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 14px;
}}
QFrame#card QLabel#cardTitle {{
    font-size: 14px; font-weight: 700; color: {HEAD};
}}

/* ---------- pane cards (หน้า Completed: อ่าน/แก้ไข) ---------- */
QFrame#paneCard {{
    background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 14px;
}}
QFrame#paneCard QLabel {{ background: transparent; }}
QFrame#paneCard QLabel#paneTitle {{
    font-size: 13px; font-weight: 700; color: {HEAD};
}}
QFrame#paneCard QTextBrowser, QFrame#paneCard QPlainTextEdit {{
    border: none; padding: 4px 2px;
}}
QPushButton#toolbtn {{ padding: 5px 10px; border-radius: 8px; }}
QLineEdit#searchEdit {{ padding: 5px 10px; }}

/* ---------- buttons ---------- */
QPushButton {{
    background: {CARD}; border: 1px solid #CFC4E4; border-radius: 9px;
    padding: 8px 16px; color: #4A3B72;
}}
QPushButton:hover {{ background: #F3EEFB; border-color: #B7A6DC; }}
QPushButton:pressed {{ background: #E7DFF6; }}
QPushButton:disabled {{ color: #B4AAC6; background: #F2EFF8; border-color: #E0DAEC; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primary:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton#primary:disabled {{ background: #C9BFE0; color: #F4F1FA; }}
QPushButton#danger {{ background: #FBEFF1; border: 1px solid #E5B8C0; color: {ERR}; }}
QPushButton#danger:hover {{ background: #F7E2E6; }}

/* ---------- inputs ---------- */
QLineEdit, QPlainTextEdit, QTextBrowser, QComboBox, QDoubleSpinBox, QSpinBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 9px;
    padding: 7px 10px; selection-background-color: {ACCENT_SOFT};
    selection-color: {HEAD};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px;
    selection-background-color: {ACCENT_SOFT}; selection-color: {HEAD};
    outline: none;
}}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 5px;
    border: 1px solid #C4B7DE; background: {CARD};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}

/* ---------- table ---------- */
QTableWidget {{
    background: {CARD}; border: 1px solid #E4DEF2; border-radius: 12px;
    gridline-color: #F0ECF8;
}}
QTableWidget::item {{ padding: 3px 6px; }}
QTableWidget::item:selected {{ background: #E4D9F5; color: {HEAD}; }}
QHeaderView::section {{
    background: #EFE9F8; color: #4A3B72; font-weight: 600;
    padding: 8px 6px; border: none; border-bottom: 1px solid #E0D7F0;
}}

/* ---------- boxes / groups ---------- */
QGroupBox {{
    background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 12px;
    margin-top: 14px; padding: 12px 10px 10px 10px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 12px; padding: 0 6px;
    color: #6B5A96; font-weight: 600;
}}

/* ---------- statusbar / tooltip / scrollbars ---------- */
QStatusBar {{ background: {PANEL}; color: #5A4E78; border-top: 1px solid #E2DBF0; }}
QStatusBar::item {{ border: none; }}
QToolTip {{
    background: {HEAD}; color: white; border: none; border-radius: 6px;
    padding: 6px 8px;
}}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #CFC4E4; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #B7A6DC; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #CFC4E4; border-radius: 5px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: #B7A6DC; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def apply_theme(app, scale: float = 1.0) -> None:
    """ตั้ง font + stylesheet ให้ QApplication (เรียกครั้งเดียวหลังสร้าง app)."""
    f = app.font()
    f.setFamily(FONT_FAMILY)
    f.setPointSizeF(_scaled_pt(scale))
    app.setFont(f)
    app.setStyleSheet(app_stylesheet(scale))
