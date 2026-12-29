# -*- coding: utf-8 -*-
"""参数表格自定义委托（颜色/复选框/线型）。"""
from PySide2.QtCore import Qt, QRect
from PySide2.QtGui import QColor, QPainter, QPen, QBrush
from PySide2.QtWidgets import QStyle, QStyledItemDelegate


class ColorDelegate(QStyledItemDelegate):
    """颜色列委托 - 绘制圆形色块"""
    def paint(self, painter, option, index):
        painter.save()
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor("#e8f0fe"))
        else:
            painter.fillRect(option.rect, QColor(255, 255, 255))
        color_hex = index.data(Qt.DisplayRole) or "#cccccc"
        color = QColor(color_hex)
        rect = option.rect
        size = min(rect.width() - 12, rect.height() - 12, 22)
        if size > 0:
            cx = rect.x() + (rect.width() - size) // 2
            cy = rect.y() + (rect.height() - size) // 2
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor("#999999"), 1))
            painter.setBrush(QBrush(color))
            painter.drawEllipse(cx, cy, size, size)
        painter.restore()


class CheckboxDelegate(QStyledItemDelegate):
    """复选框列委托 — 16x16 小巧切换开关"""
    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = option.rect
        bg = QColor("#e8f0fe") if (option.state & QStyle.State_Selected) else QColor(255, 255, 255)
        painter.fillRect(rect, bg)
        size = 16
        cx = rect.x() + (rect.width() - size) // 2
        cy = rect.y() + (rect.height() - size) // 2
        r = QRect(cx, cy, size, size)
        checked = index.data(Qt.DisplayRole) == "1"
        if checked:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#4a6cf7"))
            painter.drawRoundedRect(r, 3, 3)
            painter.setPen(QPen(Qt.white, 1.5))
            painter.drawLine(cx + 4, cy + 8, cx + 7, cy + 12)
            painter.drawLine(cx + 7, cy + 12, cx + 13, cy + 4)
        else:
            painter.setPen(QPen(QColor("#c4cbd8"), 1.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(r, 3, 3)
        painter.restore()


class LineStyleDelegate(QStyledItemDelegate):
    """线型列委托 — 所有行使用统一的线宽和长度"""
    def paint(self, painter, option, index):
        painter.save()
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor("#e8f0fe"))
        else:
            painter.fillRect(option.rect, QColor(255, 255, 255))
        linestyle = index.data(Qt.DisplayRole) or "实线"
        rect = option.rect
        # 固定线宽=1.5 和固定长度=40，居中绘制
        y = rect.y() + rect.height() // 2
        line_len = 40
        x1 = rect.x() + (rect.width() - line_len) // 2
        x2 = x1 + line_len
        style_map = {'实线': Qt.SolidLine, '虚线': Qt.DashLine,
                     '点线': Qt.DotLine, '点划线': Qt.DashDotLine}
        pen = QPen(QColor("#333333"), 1.5, style_map.get(linestyle, Qt.SolidLine))
        painter.setPen(pen)
        painter.drawLine(x1, y, x2, y)
        painter.restore()
