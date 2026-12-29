# -*- coding: utf-8 -*-
"""图像保存设置对话框（坐标/图例字号与实时预览）。"""
from PySide2.QtCore import Qt
from PySide2.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox, QPushButton, QFrame,
)


class SaveImageDialog(QDialog):
    """保存图像字体设置对话框，含预览功能"""
    def __init__(self, parent, plot_panel):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setWindowTitle("图像保存设置")
        self.plot_panel = plot_panel
        self._create_ui()

    def _create_ui(self):
        layout = QVBoxLayout(self)
        # 与主界面保持一致：沿用全局 13px 字号，不再单独放大
        layout.setContentsMargins(36, 16, 36, 16)
        layout.setSpacing(12)

        # 坐标轴字体大小（微调按钮置于文本框外部右侧）
        axis_layout = QHBoxLayout()
        axis_layout.setSpacing(10)
        axis_label = QLabel("坐标字体大小:")
        axis_label.setFixedWidth(96)
        axis_layout.addWidget(axis_label)
        self.axis_font_size = QSpinBox()
        self.axis_font_size.setRange(6, 24)
        self.axis_font_size.setValue(8)
        self.axis_font_size.setButtonSymbols(QSpinBox.NoButtons)
        self.axis_font_size.setToolTip("坐标轴标签和刻度文字的大小")
        self.axis_font_size.setMinimumWidth(80)
        axis_layout.addWidget(self.axis_font_size, 1, Qt.AlignVCenter)
        self._make_spin_buttons(self.axis_font_size, axis_layout)
        layout.addLayout(axis_layout)

        # 图例字体大小
        legend_layout = QHBoxLayout()
        legend_layout.setSpacing(10)
        legend_label = QLabel("图例文字大小:")
        legend_label.setFixedWidth(96)
        legend_layout.addWidget(legend_label)
        self.legend_font_size = QSpinBox()
        self.legend_font_size.setRange(6, 24)
        self.legend_font_size.setValue(8)
        self.legend_font_size.setButtonSymbols(QSpinBox.NoButtons)
        self.legend_font_size.setToolTip("图例区域会随文字大小自动调整")
        self.legend_font_size.setMinimumWidth(80)
        legend_layout.addWidget(self.legend_font_size, 1, Qt.AlignVCenter)
        self._make_spin_buttons(self.legend_font_size, legend_layout)
        layout.addLayout(legend_layout)

        # 数值变化时实时预览到绘图区（改变尺寸立即对显示生效）
        self.axis_font_size.valueChanged.connect(self._on_preview)
        self.legend_font_size.valueChanged.connect(self._on_preview)

        layout.addSpacing(14)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        sep.setStyleSheet("color: #e0e4ea; max-height: 1px;")
        layout.addWidget(sep)

        layout.addSpacing(14)

        # 按钮区（确定/取消铺满整行）
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondary")
        btn_layout.addWidget(self.ok_btn, 1)
        btn_layout.addWidget(self.cancel_btn, 1)
        layout.addLayout(btn_layout)

        self.setMinimumWidth(360)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

    def _make_spin_buttons(self, spin, row_layout):
        """在文本框右侧生成上下微调按钮（一行排列，垂直居中对齐）"""
        btn_style = ("QPushButton { border: 1px solid #c4cbd8; border-radius: 3px; "
                     "background: #f0f2f5; font-size: 12px; color: #4a5568; }"
                     "QPushButton:hover { background: #e8f0fe; border-color: #4a6cf7; color: #4a6cf7; }")
        up = QPushButton("▲")
        down = QPushButton("▼")
        for b in (up, down):
            b.setFixedSize(18, 18)
            b.setStyleSheet(btn_style)
        up.clicked.connect(spin.stepUp)
        down.clicked.connect(spin.stepDown)
        # 直接加入行布局并以垂直居中对齐，确保与文本框上下对齐
        row_layout.addWidget(up, 0, Qt.AlignVCenter)
        row_layout.addWidget(down, 0, Qt.AlignVCenter)

    def _on_preview(self):
        """预览：将当前字体设置实时应用到绘图区"""
        axis_font = self.axis_font_size.value()
        legend_font = self.legend_font_size.value()
        p = self.plot_panel

        p.axes.xaxis.label.set_fontsize(axis_font)
        p.axes.yaxis.label.set_fontsize(axis_font)
        p.axes.tick_params(axis='both', labelsize=axis_font)
        for right_ax in p.right_axes_dict.values():
            right_ax.yaxis.label.set_fontsize(axis_font)
            right_ax.tick_params(axis='y', labelsize=axis_font)

        legend = p.axes.get_legend()
        if legend:
            for text in legend.get_texts():
                text.set_fontsize(legend_font)

        for obj in [p.crosshair_v, p.crosshair_h, p.crosshair_text]:
            if obj is not None:
                obj.set_visible(False)

        p.figure.tight_layout(pad=1.0)
        p.canvas.draw()

    def get_settings(self):
        return {
            'axis_font_size': self.axis_font_size.value(),
            'legend_font_size': self.legend_font_size.value()
        }
