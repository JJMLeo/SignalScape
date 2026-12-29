# -*- coding: utf-8 -*-
"""无边框悬停按钮。"""
from PySide2.QtCore import Qt
from PySide2.QtWidgets import QPushButton


class HoverButton(QPushButton):
    """无边框按钮——默认透明，鼠标悬停时显示底色"""
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 4px 12px;
                color: #4a5568;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #e8f0fe;
                border-color: #c5d8f7;
                color: #4a6cf7;
            }
            QPushButton:pressed {
                background-color: #d0e0fd;
            }
        """)
