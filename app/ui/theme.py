# -*- coding: utf-8 -*-
"""表示层主题：Matplotlib 中文字体/渲染配置与 Qt 全局样式表。"""
import logging
import os

import matplotlib as mpl
import matplotlib.font_manager as fm

logger = logging.getLogger("SignalScape")
mpl.use('Qt5Agg')

# 注册系统中文字体，确保绘图区中文正常显示。
# 说明：Arial 等西文字体不含中文字形，单独作为首选会导致中文显示为方框；
# 因此显式注册系统中文字体并置于字体列表首位，中文/英文均可正常渲染。
_CJK_FONT_PATHS = [
    os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Fonts", "msyh.ttc"),
    os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Fonts", "simhei.ttf"),
    os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Fonts", "simsun.ttc"),
]
_cjk_name = None
for _fp in _CJK_FONT_PATHS:
    if os.path.exists(_fp):
        try:
            fm.fontManager.addfont(_fp)
            _cjk_name = fm.FontProperties(fname=_fp).get_name()
            break
        except Exception:
            continue

mpl.rcParams.update({
    'path.simplify': True,
    'path.simplify_threshold': 1.0,
    'agg.path.chunksize': 10000,
    'font.sans-serif': ([_cjk_name] + ['Microsoft YaHei', 'SimHei', 'Arial', 'DejaVu Sans']
                        if _cjk_name else
                        ['Microsoft YaHei', 'SimHei', 'Arial', 'DejaVu Sans']),
    'axes.unicode_minus': False,
    'font.size': 9
})

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.widgets import SpanSelector  # noqa: E402

STYLESHEET = """
QMainWindow, QDialog { background-color: #f0f2f5; }
QWidget {
    font-family: "Segoe UI", "DejaVu Sans", "Arial", "Microsoft YaHei", "微软雅黑", "SimHei", sans-serif;
    font-size: 13px; color: #2d3436;
}
QPushButton {
    background-color: transparent; color: #4a5568; border: 1px solid #c4cbd8;
    border-radius: 5px; padding: 5px 14px; font-weight: 500; min-height: 24px;
    font-size: 12px;
}
QPushButton:hover { background-color: #e8f0fe; color: #4a6cf7; border-color: #4a6cf7; }
QPushButton:pressed { background-color: #d0e0fd; color: #4a6cf7; border-color: #4a6cf7; }
QPushButton:disabled { background-color: #f0f2f5; color: #b0b8c8; border-color: #e0e4ea; }
QPushButton#secondary { background-color: #e2e8f0; color: #4a5568; border: 1px solid #c4cbd8; }
QPushButton#secondary:hover { background-color: #e8f0fe; color: #4a6cf7; border-color: #4a6cf7; }
/* 弹出对话框（系统文件对话框除外，其由 Windows 绘制）按钮统一为浅灰 + 默认轮廓风格 */
QDialog QPushButton {
    background-color: #e2e8f0; color: #4a5568; border: 1px solid #c4cbd8;
    border-radius: 5px; padding: 5px 14px; font-weight: 500; min-height: 24px;
    font-size: 12px;
}
QDialog QPushButton:hover { background-color: #e8f0fe; color: #4a6cf7; border-color: #4a6cf7; }
QDialog QPushButton:pressed { background-color: #d0e0fd; color: #4a6cf7; border-color: #4a6cf7; }
QDialog QPushButton:disabled { background-color: #f0f2f5; color: #b0b8c8; border-color: #e0e4ea; }
QToolBar {
    background-color: #ffffff; border-bottom: 1px solid #e0e4ea;
    padding: 1px 4px; spacing: 2px;
}
QToolButton {
    background: transparent; border: 1px solid #c4cbd8;
    border-radius: 3px; padding: 2px 8px; color: #4a5568; font-size: 12px;
    font-family: "SimSun", "宋体";
}
QToolBar QPushButton {
    font-family: "SimSun", "宋体";
}
QToolButton:hover { background-color: #e8f0fe; border-color: #4a6cf7; color: #4a6cf7; }
QToolButton:pressed { background-color: #d0e0fd; border-color: #4a6cf7; color: #4a6cf7; }
QToolButton:checked { background-color: #e8f0fe; border-color: #4a6cf7; color: #4a6cf7; }
QLineEdit, QTextEdit, QSpinBox {
    border: 1px solid #d1d5db; border-radius: 6px; padding: 5px 10px;
    background-color: #ffffff; selection-background-color: #4a6cf7;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus { border-color: #4a6cf7; }
QLineEdit:disabled, QTextEdit:disabled { background-color: #f3f4f6; color: #9ca3af; }
QCheckBox { spacing: 8px; color: #4a5568; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 4px; border: 2px solid #c4cbd8; }
QCheckBox::indicator:checked { background-color: #4a6cf7; border-color: #4a6cf7; }
QCheckBox::indicator:hover { border-color: #4a6cf7; }
QRadioButton { spacing: 8px; color: #4a5568; }
QRadioButton::indicator { width: 18px; height: 18px; border-radius: 10px; border: 2px solid #c4cbd8; }
QRadioButton::indicator:checked { background-color: #4a6cf7; border-color: #4a6cf7; }
QProgressBar {
    border: none; border-radius: 6px; background-color: #e8ecf1;
    height: 20px; text-align: center; font-size: 12px; color: #4a5568;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4a6cf7, stop:1 #6c8ffa); border-radius: 6px;
}
QTableWidget {
    background-color: #ffffff; alternate-background-color: #f8f9fb;
    gridline-color: #e8ecf1; border: 1px solid #e0e4ea; border-radius: 8px;
    selection-background-color: #e8f0fe; selection-color: #2d3436; outline: none;
}
QTableWidget::item, QTableView::item { padding: 1px 4px; outline: none; }
QTableWidget::item:hover, QTableView::item:hover { background-color: #f0f4ff; }
QTableWidget::item:focus, QTableView::item:focus { outline: none; border: none; }
QHeaderView::section {
    background-color: #f0f2f5; color: #4a5568; font-weight: 600;
    font-size: 12px; padding: 3px 6px; border: none;
    border-right: 1px solid #e0e4ea; border-bottom: 1px solid #e0e4ea;
}
QHeaderView::section:hover { background-color: #e4e8ee; }
QTreeWidget {
    background-color: #ffffff; border: 1px solid #e0e4ea;
    border-radius: 8px; padding: 2px; outline: none;
}
QTreeWidget::item { padding: 1px 4px; min-height: 18px; }
QTreeWidget::item:hover { background-color: #f0f4ff; }
QTreeWidget::item:selected { background-color: #e8f0fe; color: #2d3436; }
QListWidget {
    background-color: #ffffff; border: 1px solid #e0e4ea;
    border-radius: 8px; outline: none;
}
QListWidget::item { padding: 6px 8px; border-radius: 4px; }
QListWidget::item:hover { background-color: #f0f4ff; }
QListWidget::item:selected { background-color: #e8f0fe; color: #2d3436; }
QLabel { color: #4a5568; }
QLabel#title { font-size: 15px; font-weight: 600; color: #2d3436; }
QSplitter::handle { background-color: #e0e4ea; }
QSplitter::handle:horizontal { width: 2px; }
QSplitter::handle:vertical { height: 2px; }
QSplitter::handle:hover { background-color: #4a6cf7; }
QStatusBar {
    background-color: #ffffff; border-top: 1px solid #e0e4ea;
    color: #718096; font-size: 12px; padding: 2px 10px;
}
QScrollBar:vertical { background-color: #f0f2f5; width: 10px; border-radius: 5px; margin: 0; }
QScrollBar::handle:vertical { background-color: #c4cbd8; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background-color: #a0aec0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background-color: #f0f2f5; height: 10px; border-radius: 5px; }
QScrollBar::handle:horizontal { background-color: #c4cbd8; border-radius: 5px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background-color: #a0aec0; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QMenu { background-color: #ffffff; border: 1px solid #e0e4ea; border-radius: 6px; padding: 3px; }
QMenu::item { padding: 4px 28px 4px 28px; border-radius: 3px; font-size: 12px; }
QMenu::item:selected { background-color: #e8f0fe; color: #4a6cf7; }
QMenu::separator { height: 1px; background-color: #e8ecf1; margin: 2px 6px; }
QMenu::indicator { width: 14px; height: 14px; margin-left: 8px; border: 1.5px solid #b0b8c8; border-radius: 3px; background-color: #ffffff; }
QMenu::indicator:checked { border: 1.5px solid #4a6cf7; background-color: #4a6cf7; }
QFrame#card { background-color: #ffffff; border: 1px solid #e8ecf1; border-radius: 10px; }
"""
