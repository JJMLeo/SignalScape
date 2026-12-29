# -*- coding: utf-8 -*-
"""表示层应用入口：DPI 设置、图标定位与 QApplication 启动。"""
import logging
import os
import sys

logger = logging.getLogger("SignalScape")

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _resolve_app_icon():
    """兼容 开发环境 / onedir 目录版 / onefile 单文件版 三种情况下定位 Dashboard.ico"""
    candidates = []
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):                       # 单文件版
            candidates.append(os.path.join(sys._MEIPASS, "Dashboard.ico"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), "Dashboard.ico"))  # 目录版
    else:
        candidates.append(os.path.join(_PROJECT_ROOT, "Dashboard.ico"))
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _setup_windows_dpi():
    """Windows 专用：进程 DPI 感知、任务栏图标与 Qt 缩放（非 Windows 不调用）"""
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception as e:
        logger.debug("设置 DPI 感知失败: %s", e)

    # 修复任务栏图标（PyInstaller 单文件版从临时目录运行会导致任务栏图标错乱）
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p("SignalScape.App.1.0"))
    except Exception as e:
        logger.debug("设置 AppUserModelID 失败: %s", e)

    # Qt5 需要手动设置 DPI 缩放（Qt6 默认启用高 DPI 缩放）
    # 获取屏幕 DPI 并设置 QT_SCALE_FACTOR，确保 QSS 中的 px 单位正确缩放
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        if dpi > 0:
            os.environ['QT_SCALE_FACTOR'] = str(dpi / 96.0)
    except Exception as e:
        os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '1'
        logger.debug("读取屏幕 DPI 失败，改用自动缩放: %s", e)


def main():
    if sys.platform == 'win32':
        _setup_windows_dpi()

    from PySide2.QtWidgets import QApplication
    from PySide2.QtGui import QIcon
    from app.version import APP_FULL_NAME
    from app.ui.theme import STYLESHEET
    from app.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    app.setApplicationName(APP_FULL_NAME)

    # 修复标题栏/任务栏图标
    icon_path = _resolve_app_icon()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    if icon_path:
        window.setWindowIcon(QIcon(icon_path))
    window.show()
    sys.exit(app.exec_())
