"""Pastel theme — palette + global QSS (applied once on QApplication).

กติกา: สีทั้งหมดนิยามที่นี่ที่เดียว; page ต่าง ๆ ใช้แค่ objectName
("#primary", "#danger", "#card", "#h1"…) ตาม stylesheet ด้านล่าง
"""
from __future__ import annotations

# Little Paper palette: warm stationery and separate sticker colors.
BG = "#FAF8F3"
PANEL = "#F1EEE6"
CARD = "#FFFFFF"
PAPER = "#FFFEFA"
SIDEBAR = "#F2EEE5"
SIDEBAR_HOVER = "#EAE5DA"
CARD_BORDER = "#E9E4DA"
BORDER = "#DAD4C8"
ACCENT = "#52705C"
ACCENT_HOVER = "#C8DFBE"
ACCENT_PRESSED = "#BAD4AE"
ACCENT_SOFT = "#E6EFDF"
PRIMARY = "#DCEBCC"
PRIMARY_TEXT = "#344F3B"
TEXT = "#49463F"
TEXT_MUTED = "#7B766D"
HEAD = "#373D34"
PEACH = "#F6DDCC"
ROSE = "#F2DFE2"
BUTTER = "#F5EDBF"
MINT = "#DFECD9"
LILAC = "#E4E0F1"
SKY = "#DCE9EF"
OK = "#416F51"
ERR = "#A44D58"
RUN = "#486A8C"
SIDEBAR_ICON = TEXT
WARN = "#926B32"
ROW_ACTIVE = "#EFE9F8"
STATE_COLORS = {
    "queued": TEXT_MUTED, "probing": RUN, "extracting": RUN,
    "transcribing": RUN, "summarizing": RUN, "rendering": RUN,
    "completed": OK, "failed": ERR, "cancelled": TEXT_MUTED, "paused": WARN,
}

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
* {{ font-family: "{FONT_FAMILY}", "Leelawadee UI", "Tahoma", sans-serif; font-size: {pt:g}pt; }}
QWidget {{ background: {BG}; color: {TEXT}; }}
QLabel {{ background: transparent; }}
QStackedWidget {{ background: {BG}; }}
QMainWindow::separator, QSplitter::handle {{ background: transparent; width: 12px; height: 8px; }}
#sidepanel {{ background: {SIDEBAR}; border-right: 1px solid {CARD_BORDER}; }}
#sidepanel QLabel {{ background: transparent; }}
QLabel#brandTitle {{ color: {HEAD}; font-size: 17px; font-weight: 700; }}
QLabel#brandSub, QLabel#sidebarNote {{ color: {TEXT_MUTED}; font-size: 9pt; }}
QLabel#navCaption {{ color: {TEXT_MUTED}; font-size: 9pt; padding: 8px 4px; }}
QListWidget#sidenav {{ background: transparent; border: none; outline: none; }}
QLabel#h1, QLabel#documentTitle {{ color: {HEAD}; font-size: 20pt; font-weight: 700; }}
QLabel#h2 {{ color: {HEAD}; font-size: 16pt; font-weight: 700; }}
QLabel#hint {{ color: {TEXT_MUTED}; }}
QLabel#devName {{ color: {HEAD}; font-weight: 700; }}
QLabel#eyebrow {{ color: {ACCENT}; font-size: 9pt; font-weight: 600; }}
QLabel#summary {{ background: {BUTTER}; color: {TEXT}; padding: 11px 16px; border-radius: 12px; }}
QFrame#card {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 18px; }}
QFrame#card[paperTone="peach"] {{ background: #FCF0E8; }}
QFrame#card[paperTone="butter"] {{ background: #FCF8E6; }}
QFrame#card[paperTone="mint"] {{ background: #F0F5EC; }}
QFrame#card QLabel {{ background: transparent; }}
QLabel#cardTitle {{ color: {HEAD}; font-weight: 700; font-size: 11pt; }}
QFrame#paneCard {{ background: {PAPER}; border: 1px solid {CARD_BORDER}; border-radius: 15px; }}
QFrame#paneCard[paperTone="editor"] {{ background: {CARD}; border-top: 3px solid {PEACH}; }}
QFrame#paneCard[paperTone="reader"] {{ border-top: 3px solid {MINT}; }}
QFrame#paneCard QLabel {{ background: transparent; }}
QLabel#paneTitle {{ color: {TEXT_MUTED}; font-weight: 600; font-size: 10pt; }}
QFrame#paneCard QTextBrowser {{ background: {PAPER}; border: none; padding: 12px 10px; }}
QFrame#paneCard QPlainTextEdit {{ background: {CARD}; border: none; padding: 12px 10px; }}
QPushButton {{ background: {PAPER}; border: 1px solid {BORDER}; border-radius: 11px; padding: 8px 14px; color: {TEXT}; }}
QPushButton:hover {{ background: {BUTTER}; border-color: #C7BEAB; }}
QPushButton:pressed {{ background: #E8E0CF; }}
QPushButton:focus, QToolButton:focus {{ border: 2px solid {ACCENT}; }}
QPushButton:disabled {{ background: #F2F0EB; border-color: #E5E0D7; color: #ADA79C; }}
QPushButton#primary {{ background: {PRIMARY}; border: 1px solid #C6DABB; color: {PRIMARY_TEXT}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: #AEC99F; }}
QPushButton#primary:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton#primary:disabled {{ background: #ECF0E7; color: #AAAFA3; border-color: #DDE3D7; }}
QPushButton#danger {{ background: #FBEEED; color: {ERR}; border-color: #EACDCA; }}
QPushButton#danger:hover {{ background: #F6DFDC; }}
QToolButton {{ background: transparent; color: {TEXT}; border: 1px solid transparent; border-radius: 8px; padding: 4px; }}
QToolButton:hover {{ background: {BUTTER}; border-color: #E7DDA6; }}
QToolButton:pressed {{ background: {PEACH}; }}
QLineEdit, QPlainTextEdit, QTextBrowser, QComboBox, QDoubleSpinBox, QSpinBox {{ background: {PAPER}; border: 1px solid {BORDER}; border-radius: 9px; padding: 7px 10px; selection-background-color: {MINT}; selection-color: {TEXT}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
QLineEdit#searchEdit {{ background: #F5F3EC; border: none; padding: 6px 10px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView, QMenu {{ background: {PAPER}; border: 1px solid {BORDER}; selection-background-color: {MINT}; padding: 6px; }}
QMenu::item {{ padding: 8px 16px; border-radius: 6px; }}
QMenu::item:selected {{ background: {MINT}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {BORDER}; border-radius: 5px; background: {PAPER}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QListWidget#pendingFiles {{ background: {PAPER}; border: 1px solid #E7E0CF; border-radius: 12px; padding: 7px; }}
QListWidget#pendingFiles::item {{ padding: 7px 10px; border-bottom: 1px solid #F0ECE2; }}
QListWidget#pendingFiles::item:selected {{ background: {BUTTER}; color: {TEXT}; }}
QTabWidget::pane {{ border: none; background: transparent; }}
QTabBar::tab {{ background: transparent; padding: 9px 16px; margin: 2px 5px 8px 0; border-radius: 11px; color: {TEXT_MUTED}; }}
QTabBar::tab:selected {{ background: {BUTTER}; color: {TEXT}; }}
QTabBar::tab:hover {{ background: {PANEL}; }}
QTableWidget {{ background: {PAPER}; border: 1px solid {CARD_BORDER}; border-radius: 12px; gridline-color: {PANEL}; }}
QTableWidget::item {{ padding: 4px 7px; }}
QTableWidget::item:selected {{ background: {MINT}; color: {TEXT}; }}
QHeaderView::section {{ background: {PANEL}; color: {TEXT_MUTED}; padding: 10px 7px; border: none; font-weight: 600; }}
QProgressBar {{ background: {PANEL}; color: {TEXT}; border: none; border-radius: 7px; min-height: 20px; text-align: center; }}
QProgressBar::chunk {{ background: #D5E6CB; border-radius: 7px; }}
QGroupBox {{ background: {CARD}; border: 1px solid {CARD_BORDER}; border-radius: 14px; margin-top: 14px; padding: 14px 10px 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {TEXT_MUTED}; }}
QStatusBar {{ background: {BG}; color: {TEXT_MUTED}; border-top: 1px solid {CARD_BORDER}; }}
QStatusBar::item {{ border: none; }}
QToolTip {{ background: {TEXT}; color: {PAPER}; border: none; padding: 7px 10px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #D5CFC3; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:horizontal {{ background: #D5CFC3; border-radius: 4px; min-width: 30px; }}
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
