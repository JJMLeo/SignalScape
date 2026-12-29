# -*- coding: utf-8 -*-
"""表示层线程桥：工作线程 → 主线程的安全信号投递与状态栏更新工具。"""
import logging

from PySide2.QtCore import QObject, Signal

logger = logging.getLogger("SignalScape")


def _set_status_text_safe(status_bar, text):
    """安全更新状态栏文本"""
    if not status_bar:
        return
    try:
        status_bar.showMessage(text)
    except Exception as e:
        # 状态栏可能在窗口销毁后才收到跨线程消息，记日志即可
        logger.debug("更新状态栏失败: %s", e)


class SignalBridge(QObject):
    """工作线程 → 主线程 信号桥。
    所有信号在 main thread 创建，worker thread 中 emit，
    Qt 的 AutoConnection 自动转为 QueuedConnection 安全投递。
    """
    progress_update = Signal(int, str)   # value, message → 进度条
    busy_start = Signal(str)             # message → 脉冲动画
    status_message = Signal(str)         # text → 状态栏
    load_done = Signal()                 # → 关闭对话框
    load_complete = Signal(str, bool)    # file_path, success → 反馈+回调
    tree_update = Signal(str)            # file_name → 更新通道树
    show_info = Signal(str, str)         # title, message (非阻塞提示)
