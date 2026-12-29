# -*- coding: utf-8 -*-
"""有效值获取方式对话框。"""
from PySide2.QtCore import Qt
from PySide2.QtGui import QCursor
from PySide2.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QButtonGroup,
    QRadioButton, QPushButton, QCheckBox,
)

from app.core.config import Config


class EffectiveValueDialog(QDialog):
    """有效值获取方式对话框"""
    def __init__(self, parent, data_manager):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setWindowTitle("有效值获取方式")
        self.data_manager = data_manager
        self._create_ui()
        self.adjustSize()
        pos = QCursor.pos()
        self.move(pos)

    def _create_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 36, 16)

        label = QLabel("请选择有效值计算方式：")
        label.setStyleSheet("font-weight: 600; font-size: 13px; color: #2d3436;")
        layout.addWidget(label)
        layout.addSpacing(10)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        sep.setStyleSheet("color: #e0e4ea; max-height: 1px;")
        layout.addWidget(sep)
        layout.addSpacing(12)

        self._radio_group = QButtonGroup(self)
        choices = list(Config.EFFECTIVE_VALUE_METHODS.keys())
        default_idx = choices.index(self.data_manager.effective_value_method)
        self._radio_buttons = []
        for i, choice in enumerate(choices):
            rb = QRadioButton(choice)
            if i == default_idx:
                rb.setChecked(True)
            self._radio_group.addButton(rb, i)
            layout.addWidget(rb)
            self._radio_buttons.append(rb)

        layout.addSpacing(8)
        self.shadow_check = QCheckBox("显示有效值阴影（按窗口宽度）")
        self.shadow_check.setChecked(self.data_manager.show_effective_shadow)
        self.shadow_check.setToolTip("选中后，红蓝竖直线两侧会显示半透明阴影区域，宽度等于有效值计算窗口")
        layout.addWidget(self.shadow_check)
        layout.addSpacing(8)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondary")
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

    def GetSelectedMethod(self):
        choices = list(Config.EFFECTIVE_VALUE_METHODS.keys())
        selected_idx = 0
        for i, rb in enumerate(self._radio_buttons):
            if rb.isChecked():
                selected_idx = i
                break
        return (choices[selected_idx],
                Config.EFFECTIVE_VALUE_METHODS[choices[selected_idx]],
                self.shadow_check.isChecked())
