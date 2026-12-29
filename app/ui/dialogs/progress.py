# -*- coding: utf-8 -*-
"""加载/处理进度对话框。"""
from PySide2.QtCore import Qt, QTimer, Signal
from PySide2.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton, QMessageBox,
)


class ProgressDialog(QDialog):
    """进度条对话框 — 非模态，不阻塞事件循环"""
    load_cancelled = Signal()

    def __init__(self, parent, title="处理中", message="正在加载文件..."):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setWindowModality(Qt.WindowModal)
        self._import_stopped = False
        self._busy_mode = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        self.message_label = QLabel(message)
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet("font-size: 13px; color: #4a5568;")
        layout.addWidget(self.message_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondary")
        self.cancel_btn.clicked.connect(self._on_cancel)
        layout.addWidget(self.cancel_btn, alignment=Qt.AlignRight)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._on_pulse)
        self._pulse_value = 0

    def _on_cancel(self):
        ret = QMessageBox.question(self, "停止导入",
                                   "确定要停止当前文件的导入吗？\n已加载的部分数据将被丢弃。",
                                   QMessageBox.Yes | QMessageBox.No)
        if ret == QMessageBox.Yes:
            self._import_stopped = True
            self.load_cancelled.emit()
            self.stop_busy()
            self.hide()

    def update_progress(self, value, message=None):
        """更新进度 — 从主线程调用（通过 QTimer.singleShot）"""
        if self._import_stopped:
            return
        if self._busy_mode:
            self.stop_busy()
        if message:
            self.message_label.setText(message)
        self.progress.setValue(value)

    def start_busy(self, message=None):
        if self._import_stopped:
            return
        if not self._busy_mode:
            self._busy_mode = True
            self._pulse_value = 0
            self.progress.setRange(0, 0)
            self._pulse_timer.start(50)
        if message:
            self.message_label.setText(message)

    def stop_busy(self):
        if self._busy_mode:
            self._busy_mode = False
            self._pulse_timer.stop()
            self.progress.setRange(0, 100)

    def _on_pulse(self):
        if self._pulse_value < 90:
            self._pulse_value += 2
        self.progress.setValue(self._pulse_value)

    def finish(self):
        self.stop_busy()
        self.progress.setValue(100)
        self.hide()

    def close_dialog(self):
        self.stop_busy()
        self.hide()
