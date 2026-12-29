# -*- coding: utf-8 -*-
"""支持自定义 placeholder 颜色的 QLineEdit。"""
from PySide2.QtGui import QColor, QPainter
from PySide2.QtWidgets import QLineEdit


class PlaceholderLineEdit(QLineEdit):
    """Qt5 中 QSS/QPalette 无法设置 placeholder 颜色，通过 paintEvent 自定义绘制"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._ph_color = QColor("#999999")
        self._ph_text = ""

    def setPlaceholderText(self, text):
        self._ph_text = text
        self.update()

    def setPlaceholderColor(self, color):
        self._ph_color = QColor(color)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.text() and self._ph_text:
            painter = QPainter(self)
            painter.setPen(self._ph_color)
            rect = self.cursorRect()
            painter.drawText(rect.x(),
                             rect.y() + (rect.height() - self.fontMetrics().height()) // 2
                             + self.fontMetrics().ascent(),
                             self._ph_text)
