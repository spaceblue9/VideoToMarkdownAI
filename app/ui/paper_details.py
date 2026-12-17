"""Painted stationery details for the Little Paper desktop theme."""
from PySide6 import QtCore, QtGui, QtWidgets

from . import theme
from .icons import icon

NAV = (
    ("folder", "Import", "PEACH"), ("mic", "Record", "ROSE"),
    ("queue", "Queue", "BUTTER"), ("file", "Documents", "MINT"),
    ("settings", "Settings", "LILAC"), ("info", "About", "SKY"),
)


class PaperMark(QtWidgets.QWidget):
    """A folded note with a sound wave, drawn without image/font dependencies."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(58, 58)
        self.setAccessibleName("Video to Markdown — สมุดเสียง")

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(theme.PEACH))
        painter.drawRoundedRect(QtCore.QRectF(2, 3, 52, 52), 18, 18)
        painter.translate(28, 28)
        painter.rotate(-8)
        painter.setPen(QtGui.QPen(QtGui.QColor(theme.TEXT), 1.6))
        painter.setBrush(QtGui.QColor(theme.PAPER))
        path = QtGui.QPainterPath()
        path.moveTo(-13, -17)
        for point in ((6, -17), (14, -9), (14, 18), (-13, 18), (-13, -17)):
            path.lineTo(*point)
        painter.drawPath(path)
        painter.drawLine(6, -17, 6, -9)
        painter.drawLine(6, -9, 14, -9)
        for x, height in ((-7, 4), (-2, 8), (3, 5), (8, 2)):
            painter.drawLine(x, -height + 3, x, height + 3)
        painter.end()


class StickerNavigation(QtWidgets.QStyledItemDelegate):
    """Two-line navigation labels on individual pastel icon badges."""
    def sizeHint(self, option, index):
        return QtCore.QSize(208, max(62, int(option.fontMetrics.height() * 2.7)))

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        area = QtCore.QRectF(option.rect).adjusted(0, 3, -1, -3)
        selected = bool(option.state & QtWidgets.QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QtWidgets.QStyle.StateFlag.State_MouseOver)
        painter.setPen(QtGui.QPen(QtGui.QColor(theme.BORDER), 1) if selected else QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(theme.PAPER if selected else theme.SIDEBAR_HOVER if hover else theme.SIDEBAR))
        painter.drawRoundedRect(area, 13, 13)
        name, subtitle, tone = NAV[index.row()]
        badge = QtCore.QRectF(area.left() + 9, area.center().y() - 17, 34, 34)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(getattr(theme, tone)))
        painter.drawRoundedRect(badge, 11, 11)
        icon(name, theme.TEXT).paint(painter, badge.adjusted(8, 8, -8, -8).toRect())
        font = QtGui.QFont(option.font)
        font.setWeight(QtGui.QFont.Weight.DemiBold if selected else QtGui.QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(theme.TEXT))
        text_rect = area.adjusted(53, 5, -12, -area.height() / 2 + 2)
        painter.drawText(text_rect, QtCore.Qt.AlignmentFlag.AlignVCenter, index.data())
        font.setPointSizeF(8.5)
        font.setWeight(QtGui.QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(theme.TEXT_MUTED))
        painter.drawText(area.adjusted(53, area.height() / 2 - 1, -12, -5),
                         QtCore.Qt.AlignmentFlag.AlignVCenter, subtitle)
        painter.restore()
