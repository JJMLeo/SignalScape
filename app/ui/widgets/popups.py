# -*- coding: utf-8 -*-
"""颜色/线型/线宽弹出选择控件。"""
from PySide2.QtCore import Qt, QPoint, Signal
from PySide2.QtGui import QColor, QPainter, QPen
from PySide2.QtWidgets import QWidget

from app.core.config import Config


class ColorPopupWidget(QWidget):
    """颜色选择弹出窗 — 用 paintEvent 自绘色块，避免 QSS 干扰"""
    color_selected = Signal(str)

    def __init__(self, parent, colors):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self._colors = colors
        self._hover_idx = -1
        cols = 6
        rows = (len(colors) + cols - 1) // cols
        self._cols = cols
        self._rows = rows
        self._cell = 36
        self._pad = 8
        w = cols * self._cell + self._pad * 2
        h = rows * self._cell + self._pad * 2
        self.setFixedSize(w, h)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # 背景
        p.setPen(QPen(QColor("#e0e4ea"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        # 色块
        r0 = self._cell // 2
        for i, hex_code in enumerate(self._colors):
            col = i % self._cols
            row = i // self._cols
            cx = self._pad + col * self._cell + self._cell // 2
            cy = self._pad + row * self._cell + self._cell // 2
            radius = r0 - 5
            # hover 时加蓝色外圈
            if i == self._hover_idx:
                p.setPen(QPen(QColor("#4a6cf7"), 3))
            else:
                p.setPen(QPen(QColor("#cccccc"), 1))
            p.setBrush(QColor(hex_code))
            p.drawEllipse(QPoint(cx, cy), radius, radius)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = self._pos_to_index(pos)
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = self._pos_to_index(pos)
        if 0 <= idx < len(self._colors):
            self._select(self._colors[idx])

    def _pos_to_index(self, pos):
        x = pos.x() - self._pad
        y = pos.y() - self._pad
        if x < 0 or y < 0:
            return -1
        col = x // self._cell
        row = y // self._cell
        if col >= self._cols or row >= self._rows:
            return -1
        return row * self._cols + col

    def _select(self, hex_code):
        self.color_selected.emit(hex_code)
        self.close()


class LineStylePopupWidget(QWidget):
    """线型选择弹出窗 — 用 paintEvent 自绘，避免 QSS 干扰"""
    style_selected = Signal(str)

    def __init__(self, parent):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self._items = list(Config.LINESTYLE_MAP.items())
        self._hover_idx = -1
        self._item_h = 30
        self._w = 150
        self.setFixedSize(self._w, len(self._items) * self._item_h + 8)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # 背景
        p.setPen(QPen(QColor("#e0e4ea"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        # 各项
        style_map = {'-': Qt.SolidLine, '--': Qt.DashLine,
                     ':': Qt.DotLine, '-.': Qt.DashDotLine}
        for i, (name, code) in enumerate(self._items):
            y = 4 + i * self._item_h
            # hover 背景
            if i == self._hover_idx:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#e8f0fe"))
                p.drawRoundedRect(4, y, self._w - 8, self._item_h - 2, 4, 4)
            # 线型示意
            p.setPen(QPen(QColor("#333333"), 2,
                          style_map.get(code, Qt.SolidLine)))
            p.drawLine(14, y + self._item_h // 2, 60, y + self._item_h // 2)
            # 名称
            p.setPen(QColor("#2d3436"))
            font = p.font()
            font.setPointSize(10)
            p.setFont(font)
            p.drawText(70, y, 70, self._item_h - 2,
                       Qt.AlignVCenter | Qt.AlignLeft, name)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = (pos.y() - 4) // self._item_h
        if 0 <= idx < len(self._items) and idx != self._hover_idx:
            self._hover_idx = idx
            self.update()
        elif idx < 0 or idx >= len(self._items):
            if self._hover_idx != -1:
                self._hover_idx = -1
                self.update()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = (pos.y() - 4) // self._item_h
        if 0 <= idx < len(self._items):
            self._select(self._items[idx][0])

    def _select(self, style_name):
        self.style_selected.emit(style_name)
        self.close()


class LineWidthPopupWidget(QWidget):
    """线宽选择弹出窗 — paintEvent 自绘不同粗细的线段"""
    width_selected = Signal(str)

    def __init__(self, parent):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self._items = Config.LINEWIDTH_CHOICES
        self._hover_idx = -1
        self._item_h = 28
        self._w = 120
        self.setFixedSize(self._w, len(self._items) * self._item_h + 8)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#e0e4ea"), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 6, 6)
        for i, lw in enumerate(self._items):
            y = 4 + i * self._item_h
            if i == self._hover_idx:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#e8f0fe"))
                p.drawRoundedRect(4, y, self._w - 8, self._item_h - 2, 4, 4)
            w = float(lw)
            p.setPen(QPen(QColor("#333333"), w, Qt.SolidLine))
            p.drawLine(14, y + self._item_h // 2, 50, y + self._item_h // 2)
            p.setPen(QColor("#2d3436"))
            font = p.font()
            font.setPointSize(10)
            p.setFont(font)
            p.drawText(58, y, 50, self._item_h - 2,
                       Qt.AlignVCenter | Qt.AlignLeft, lw)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = (pos.y() - 4) // self._item_h
        if 0 <= idx < len(self._items) and idx != self._hover_idx:
            self._hover_idx = idx
            self.update()
        elif not (0 <= idx < len(self._items)):
            if self._hover_idx != -1:
                self._hover_idx = -1
                self.update()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, 'position') else event.pos()
        idx = (pos.y() - 4) // self._item_h
        if 0 <= idx < len(self._items):
            self._select(self._items[idx])

    def _select(self, lw):
        self.width_selected.emit(lw)
        self.close()
