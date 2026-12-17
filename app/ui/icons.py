"""Small vector icons painted by Qt; no external assets or icon fonts."""
from PySide6 import QtCore, QtGui, QtWidgets

from . import theme

PATHS = {
    "zoom_in": [[(16, 16), (22, 22)], [(7, 10), (13, 10)], [(10, 7), (10, 13)]],
    "zoom_out": [[(16, 16), (22, 22)], [(7, 10), (13, 10)]],
    "edit": [[(4, 16), (16, 4), (20, 8), (8, 20), (3, 21), (4, 16)], [(13, 7), (17, 11)]],
    "file": [[(7, 3), (14, 3), (19, 8), (19, 21), (5, 21), (5, 3), (7, 3)], [(14, 3), (14, 8), (19, 8)], [(8, 13), (16, 13)], [(8, 17), (14, 17)]],
    "folder": [[(3, 7), (3, 20), (21, 20), (21, 7), (12, 7), (10, 4), (3, 4), (3, 7)]],
    "save": [[(4, 3), (18, 3), (21, 6), (21, 21), (3, 21), (3, 3), (4, 3)], [(7, 3), (7, 10), (16, 10), (16, 3)], [(7, 21), (7, 15), (17, 15), (17, 21)]],
    "copy": [[(8, 8), (21, 8), (21, 21), (8, 21), (8, 8)], [(16, 4), (3, 4), (3, 16)]],
    "export": [[(12, 3), (12, 15)], [(7, 8), (12, 3), (17, 8)], [(4, 14), (4, 21), (20, 21), (20, 14)]],
    "play": [[(8, 4), (20, 12), (8, 20), (8, 4)]],
    "mic": [[(8, 4), (8, 12), (10, 15), (14, 15), (16, 12), (16, 4), (14, 2), (10, 2), (8, 4)], [(4, 11), (4, 14), (8, 18), (16, 18), (20, 14), (20, 11)], [(12, 18), (12, 22)], [(8, 22), (16, 22)]],
    "queue": [[(8, 6), (21, 6)], [(8, 12), (21, 12)], [(8, 18), (21, 18)], [(3, 6), (4, 6)], [(3, 12), (4, 12)], [(3, 18), (4, 18)]],
    "settings": [[(3, 6), (21, 6)], [(3, 12), (21, 12)], [(3, 18), (21, 18)], [(8, 3), (8, 9)], [(16, 9), (16, 15)], [(10, 15), (10, 21)]],
    "info": [[(12, 10), (12, 17)], [(12, 6), (12, 7)]],
    "code": [[(8, 6), (2, 12), (8, 18)], [(16, 6), (22, 12), (16, 18)], [(14, 3), (10, 21)]],
    "image": [[(3, 3), (21, 3), (21, 21), (3, 21), (3, 3)], [(3, 17), (9, 11), (14, 16), (17, 13), (21, 17)]],
    "link": [[(9, 15), (6, 18), (3, 15), (3, 12), (8, 7), (11, 7)], [(13, 17), (16, 17), (21, 12), (21, 9), (18, 6), (15, 9)], [(8, 16), (16, 8)]],
    "more": [[(5, 11), (5, 13)], [(12, 11), (12, 13)], [(19, 11), (19, 13)]],
    "left": [[(15, 5), (8, 12), (15, 19)]],
    "right": [[(9, 5), (16, 12), (9, 19)]],
    "refresh": [[(20, 9), (17, 4), (9, 3), (4, 7), (3, 14), (7, 20), (15, 21), (20, 17)], [(20, 3), (20, 9), (14, 9)]],
    "close": [[(6, 6), (18, 18)], [(18, 6), (6, 18)]],
    "trash": [[(4, 6), (20, 6)], [(9, 6), (9, 3), (15, 3), (15, 6)], [(6, 6), (7, 21), (17, 21), (18, 6)], [(10, 10), (10, 17)], [(14, 10), (14, 17)]],
    "download": [[(12, 3), (12, 16)], [(7, 11), (12, 16), (17, 11)], [(4, 17), (4, 21), (20, 21), (20, 17)]],
}


def icon(name: str, color: str | None = None) -> QtGui.QIcon:
    result = QtGui.QIcon()
    for mode, ink in ((QtGui.QIcon.Mode.Normal, color or theme.TEXT_MUTED),
                      (QtGui.QIcon.Mode.Disabled, theme.BORDER)):
        pix = QtGui.QPixmap(48, 48)
        pix.setDevicePixelRatio(2)
        pix.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pix)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QColor(ink), 1.7, QtCore.Qt.PenStyle.SolidLine,
                                 QtCore.Qt.PenCapStyle.RoundCap, QtCore.Qt.PenJoinStyle.RoundJoin))
        for points in PATHS.get(name, PATHS["file"]):
            path = QtGui.QPainterPath(QtCore.QPointF(*points[0]))
            for point in points[1:]:
                path.lineTo(*point)
            painter.drawPath(path)
        if name == "info":
            painter.drawEllipse(QtCore.QRectF(2, 2, 20, 20))
        if name in ("zoom_in", "zoom_out"):
            painter.drawEllipse(QtCore.QRectF(3, 3, 14, 14))
        painter.end()
        result.addPixmap(pix, mode)
    return result


def decorate_buttons(root):
    """Apply consistent icons to existing buttons, preserving their signals/text."""
    keywords = (("save", "save"), ("บันทึก", "save"), ("คัดลอก", "copy"), ("export", "export"),
                ("ลบ", "trash"), ("ล้าง", "trash"), ("ยกเลิก", "close"), ("stop", "close"),
                ("รีเฟรช", "refresh"), ("retry", "refresh"), ("รันซ้ำ", "refresh"),
                ("ดาวน์โหลด", "download"), ("record", "mic"), ("เริ่ม", "play"),
                ("queue", "queue"), ("โฟลเดอร์", "folder"), ("เปิด", "folder"), ("เลือก", "folder"))
    for button in root.findChildren(QtWidgets.QPushButton):
        if not button.icon().isNull():
            continue
        name = next((name for word, name in keywords if word in button.text().lower()), "settings")
        color = theme.PRIMARY_TEXT if button.objectName() == "primary" else theme.TEXT_MUTED
        button.setIcon(icon(name, color))
        button.setIconSize(QtCore.QSize(18, 18))
