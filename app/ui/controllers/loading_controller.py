# -*- coding: utf-8 -*-
"""表示层控制器：把数据层 DataManager 的加载过程接到进度对话框与信号桥。"""
import logging
import os.path as osp
import threading

from PySide2.QtCore import Qt, QTimer
from PySide2.QtWidgets import QMessageBox

from app.ui.bridge import SignalBridge, _set_status_text_safe
from app.ui.dialogs.progress import ProgressDialog

logger = logging.getLogger("SignalScape")


def show_load_feedback(data_manager, parent_window, file_name):
    """加载完成后仅在状态栏提示，不弹出对话框"""
    msg_parts = []
    if data_manager._last_excluded_count > 0:
        msg_parts.append(f"已排除 {data_manager._last_excluded_count} 个通道")
        data_manager._last_excluded_count = 0
    if data_manager._last_load_error and data_manager._last_load_error[0] == file_name:
        msg_parts.append(f"加载失败: {data_manager._last_load_error[1]}")
        data_manager._last_load_error = None
    if msg_parts and hasattr(parent_window, 'status_bar'):
        parent_window.status_bar.showMessage(" | ".join(msg_parts))


def _on_single_load_done(data_manager, file_path, success, parent_window,
                         original_file_name, on_finish_callback):
    """单文件加载完成回调（主线程执行）"""
    show_load_feedback(data_manager, parent_window, original_file_name)
    if on_finish_callback:
        on_finish_callback(file_path, success)


def load_tdms_file_with_progress(data_manager, file_path, parent_window,
                                 on_finish_callback=None):
    """启动带进度条的异步文件加载（SignalBridge 跨线程通信）"""
    original_file_name = osp.basename(file_path)
    data_manager._cancel_load = False

    bridge = SignalBridge()
    dialog = ProgressDialog(parent_window, "加载文件",
                            f"准备加载文件:\n{original_file_name}")
    dialog.setWindowModality(Qt.ApplicationModal)

    # 信号 → 对话框
    bridge.progress_update.connect(dialog.update_progress)
    bridge.busy_start.connect(dialog.start_busy)
    bridge.load_done.connect(dialog.finish)
    dialog.load_cancelled.connect(lambda: setattr(data_manager, '_cancel_load', True))
    dialog.load_cancelled.connect(dialog.close_dialog)

    # 信号 → 加载完成后的反馈和回调（主线程安全执行）
    bridge.load_complete.connect(
        lambda fp, ok: _on_single_load_done(
            data_manager, fp, ok, parent_window, original_file_name, on_finish_callback))

    # 状态栏
    main_frame = parent_window
    if hasattr(main_frame, 'status_bar'):
        bridge.status_message.connect(lambda m: _set_status_text_safe(main_frame.status_bar, m))

    # 非阻塞提示
    bridge.show_info.connect(
        lambda t, m: QTimer.singleShot(200, lambda: QMessageBox.information(parent_window, t, m)))

    def target():
        with data_manager._loading_lock:
            if original_file_name in data_manager.files_data and len(data_manager.files_data[original_file_name]) > 0:
                bridge.show_info.emit("提示", f"文件 '{original_file_name}' 已经打开！")
                bridge.load_done.emit()
                return

            def _progress_cb(value, message):
                if not data_manager._cancel_load:
                    bridge.progress_update.emit(value, message)
                    bridge.status_message.emit(f"正在加载: {original_file_name} ({value}%)")

            bridge.busy_start.emit(f"正在解析文件元数据:\n{original_file_name}\n请稍候...")
            bridge.status_message.emit(f"解析中: {original_file_name}")

            success = data_manager.load_tdms_file(file_path, _progress_cb, parent_window)

            if data_manager._cancel_load:
                if original_file_name in data_manager.files_data:
                    del data_manager.files_data[original_file_name]
                if original_file_name in data_manager.tdms_files:
                    del data_manager.tdms_files[original_file_name]
                bridge.status_message.emit("已取消加载")
                return

            bridge.status_message.emit(f"文件读取完成: {original_file_name}")
            bridge.load_done.emit()
            bridge.load_complete.emit(file_path, success)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    dialog.show()
