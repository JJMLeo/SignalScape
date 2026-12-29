# -*- coding: utf-8 -*-
"""导入选项设置对话框。"""
from PySide2.QtCore import Qt
from PySide2.QtGui import QCursor
from PySide2.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QCheckBox,
    QPushButton, QFrame,
)


class ImportOptionsDialog(QDialog):
    """导入选项设置对话框"""
    def __init__(self, parent, data_manager):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setWindowTitle("导入选项")
        self.data_manager = data_manager
        self._create_ui()
        self._load_settings()
        self.adjustSize()
        pos = QCursor.pos()
        self.move(pos)
        self.adjustSize()
        pos = QCursor.pos()
        self.move(pos)

    def _create_ui(self):
        # 上下微调按钮置于文本框外部右侧（不覆盖文字）
        self.setStyleSheet("""
            QSpinBox { padding-right: 2px; }
            QSpinBox::up-button {
                subcontrol-origin: margin;
                subcontrol-position: top right;
                right: -20px; width: 18px; height: 16px;
                border: 1px solid #c4cbd8; border-radius: 3px; background: #f0f2f5;
            }
            QSpinBox::down-button {
                subcontrol-origin: margin;
                subcontrol-position: bottom right;
                right: -20px; width: 18px; height: 16px;
                border: 1px solid #c4cbd8; border-radius: 3px; background: #f0f2f5;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: #e3e8f0; }
            QSpinBox::up-arrow, QSpinBox::down-arrow { width: 8px; height: 8px; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 36, 16)

        title = QLabel("导入时自动跳过参数名包含以下字样的参数：")
        title.setStyleSheet("font-weight: 600; font-size: 13px; color: #2d3436;")
        layout.addWidget(title)
        layout.addSpacing(10)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        sep.setStyleSheet("color: #e0e4ea; max-height: 1px;")
        layout.addWidget(sep)
        layout.addSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(8)
        self.cb_fault = QCheckBox('故障')
        self.cb_reserve = QCheckBox('保留')
        self.cb_predefined = QCheckBox('预留')
        self.cb_standby = QCheckBox('备用')
        self.cb_idle = QCheckBox('空闲')
        self.cb_delete = QCheckBox('删除')
        grid.addWidget(self.cb_fault, 0, 0)
        grid.addWidget(self.cb_reserve, 0, 1)
        grid.addWidget(self.cb_predefined, 0, 2)
        grid.addWidget(self.cb_standby, 1, 0)
        grid.addWidget(self.cb_idle, 1, 1)
        grid.addWidget(self.cb_delete, 1, 2)
        layout.addLayout(grid)
        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondary")
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.ok_btn.clicked.connect(self._on_ok)
        self.cancel_btn.clicked.connect(self._on_cancel)

    def _load_settings(self):
        self.cb_fault.setChecked(self.data_manager.skip_fault_params)
        self.cb_reserve.setChecked(self.data_manager.skip_reserve_params)
        self.cb_predefined.setChecked(self.data_manager.skip_predefined_params)
        self.cb_standby.setChecked(self.data_manager.skip_standby_params)
        self.cb_idle.setChecked(self.data_manager.skip_idle_params)
        self.cb_delete.setChecked(self.data_manager.skip_delete_params)

    def _save_settings(self):
        self.data_manager.skip_fault_params = self.cb_fault.isChecked()
        self.data_manager.skip_reserve_params = self.cb_reserve.isChecked()
        self.data_manager.skip_predefined_params = self.cb_predefined.isChecked()
        self.data_manager.skip_standby_params = self.cb_standby.isChecked()
        self.data_manager.skip_idle_params = self.cb_idle.isChecked()
        self.data_manager.skip_delete_params = self.cb_delete.isChecked()

    def _on_ok(self):
        self._save_settings()
        self.accept()

    def _on_cancel(self):
        self.reject()
