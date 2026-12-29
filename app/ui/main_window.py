# -*- coding: utf-8 -*-
"""表示层主窗口：工具栏、通道树、参数表格与绘图面板的装配与交互。"""
import logging
import os.path as osp
import threading

from PySide2.QtCore import QTimer, QSize, Qt
from PySide2.QtGui import QColor, QKeySequence
from PySide2.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget,
    QTreeWidgetItem, QSplitter, QMessageBox, QFileDialog, QToolBar,
    QStatusBar, QMenu, QShortcut, QDialog,
)

from app.version import APP_FULL_NAME
from app.core.config import Config
from app.data.data_manager import DataManager
from app.services.analysis_service import AnalysisService
from app.ui.bridge import SignalBridge
from app.ui.controllers.loading_controller import load_tdms_file_with_progress
from app.ui.dialogs import (
    ImportOptionsDialog, EffectiveValueDialog,
    UserGuideDialog, ProgressDialog, AutoRecordDialog,
)
from app.ui.widgets import PlaceholderLineEdit, HoverButton
from app.ui.views import PlotView, ParameterTableView

logger = logging.getLogger("SignalScape")


class MainWindow(QMainWindow):
    """主窗口：只负责界面装配与交互，业务用例委托应用服务/领域层。"""

    def __init__(self, data_manager=None):
        super().__init__()
        self.setWindowTitle(f"{APP_FULL_NAME} - 轻量可视化数据分析工具")

        self.data_manager = data_manager or DataManager()
        self._analysis_service = AnalysisService()

        # 防抖定时器
        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.timeout.connect(self._on_redraw_timer)

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._perform_search)

        # 时间轴缓存：按 (点数, 采样间隔) 复用，避免每次重绘都新建大数组
        self._time_axis_cache = {}

        self._create_ui()
        self._create_button_bar()
        self._create_status_bar()
        self._setup_shortcuts()
        self.showMaximized()

    def closeEvent(self, event):
        """窗口关闭：停止定时器、标记取消加载并释放文件句柄与数据缓存"""
        try:
            self.data_manager._cancel_load = True
            self._redraw_timer.stop()
            self._search_timer.stop()
            self.data_manager.clear()  # 关闭 TDMS 句柄并释放缓存
            self._time_axis_cache.clear()
        except Exception as e:
            logger.warning("关闭窗口时释放资源失败: %s", e)
        super().closeEvent(event)

    def _create_button_bar(self):
        """创建按钮栏"""
        bar = QToolBar(self)
        bar.setMovable(False)
        bar.setIconSize(QSize(16, 16))
        bar.setStyleSheet("""
            QToolBar { background-color: #ffffff; border-bottom: 1px solid #e0e4ea; padding: 2px 8px; spacing: 4px; }
        """)

        buttons = [
            ("打开数据文件", self._on_open, "Ctrl+O"),
            ("批量打开", self._on_batch_open, "Ctrl+B"),
            ("导入选项", self._on_import_options, "Ctrl+I"),
            ("有效值计算方式", self._on_effective_value_settings, "Ctrl+E"),
            ("性能数据自动录取", self._on_auto_record, "Ctrl+R"),
            ("使用教程", self._on_show_guide, "F1"),
        ]

        for i, (name, handler, key_text) in enumerate(buttons):
            if i in (2, 4):
                bar.addSeparator()
            btn = HoverButton(f"{name} ({key_text})", bar)
            btn.setToolTip(f"{name}    快捷键: {key_text}")
            btn.clicked.connect(handler)
            bar.addWidget(btn)

        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, bar)

    def _create_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_splitter_proportions()

    def _setup_shortcuts(self):
        shortcuts = [
            ("Ctrl+O", self._on_open),
            ("Ctrl+B", self._on_batch_open),
            ("Ctrl+I", self._on_import_options),
            ("Ctrl+E", self._on_effective_value_settings),
            ("Ctrl+R", self._on_auto_record),
            ("F1", self._on_show_guide),
        ]
        for key, handler in shortcuts:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(handler)

    def _on_show_guide(self):
        dlg = UserGuideDialog(self)
        dlg.exec_()

    def _on_auto_record(self):
        dlg = AutoRecordDialog(self)
        dlg.exec_()

    def _create_ui(self):
        """创建主界面"""
        central = QWidget()
        self.setCentralWidget(central)

        self.main_splitter = QSplitter(Qt.Horizontal)
        left_panel = self._create_left_panel()
        right_panel = self._create_right_panel()
        self.main_splitter.addWidget(left_panel)
        self.main_splitter.addWidget(right_panel)
        self.main_splitter.setChildrenCollapsible(False)
        # 延迟到窗口显示后按比例设置分割位置
        QTimer.singleShot(50, self._update_splitter_proportions)
        self.main_splitter.splitterMoved.connect(lambda: setattr(self, '_user_resized', True))
        self._user_resized = False

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.main_splitter)

    def _update_splitter_proportions(self):
        """按 25%:75% 的比例设置左右分割区"""
        if self._user_resized:
            return
        total = self.main_splitter.width()
        if total > 0:
            left = int(total * 0.25)
            self.main_splitter.setSizes([left, total - left])

    def _create_left_panel(self):
        panel = QWidget()
        panel.setStyleSheet("background-color: #f8f9fb;")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 搜索框
        search_layout = QHBoxLayout()
        search_label = QLabel(" 搜索：")
        search_label.setStyleSheet("font-size: 13px; color: #4a5568;")
        search_layout.addWidget(search_label)
        self.search_ctrl = PlaceholderLineEdit()
        self.search_ctrl.setPlaceholderText("输入关键字过滤通道...")
        self.search_ctrl.textChanged.connect(self._on_search_text_change)
        self.search_ctrl.setFixedHeight(28)
        self.search_ctrl.setStyleSheet("padding: 3px 10px;")
        search_layout.addWidget(self.search_ctrl)
        layout.addLayout(search_layout)

        # 通道树
        self.channel_tree = QTreeWidget()
        self.channel_tree.setHeaderHidden(True)
        layout.addWidget(self.channel_tree, 1)

        self.channel_tree.itemDoubleClicked.connect(self._on_channel_activated)
        self.channel_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.channel_tree.customContextMenuRequested.connect(self._on_tree_context_menu)

        return panel

    def _on_tree_context_menu(self, pos):
        item = self.channel_tree.itemAt(pos)
        if not item:
            return
        # 仅文件节点（顶层节点）显示右键菜单
        parent = item.parent()
        if parent is None and item.childCount() > 0:
            menu = QMenu(self)
            unload_action = menu.addAction("卸载文件")
            action = menu.exec_(self.channel_tree.viewport().mapToGlobal(pos))
            if action == unload_action:
                self._on_unload_file(item)

    def _on_search_text_change(self):
        self._search_timer.start(250)

    def _perform_search(self):
        search_term = self.search_ctrl.text().strip()
        if not search_term:
            self._rebuild_full_tree()
            self.status_bar.showMessage("就绪")
            return

        self.channel_tree.clear()
        matched_count = 0
        search_term_lower = search_term.lower()

        for file_name, groups in self.data_manager.files_data.items():
            file_item = None
            file_matched = search_term_lower in file_name.lower()
            if file_matched:
                file_item = QTreeWidgetItem([file_name])
                self.channel_tree.addTopLevelItem(file_item)
                matched_count += 1

            for group_name, channels in groups.items():
                group_item = None
                group_matched = search_term_lower in group_name.lower()
                if group_matched:
                    if not file_item:
                        file_item = QTreeWidgetItem([file_name])
                        self.channel_tree.addTopLevelItem(file_item)
                    group_item = QTreeWidgetItem([group_name])
                    file_item.addChild(group_item)
                    matched_count += 1

                for channel_name in channels.keys():
                    if search_term_lower in channel_name.lower():
                        if not file_item:
                            file_item = QTreeWidgetItem([file_name])
                            self.channel_tree.addTopLevelItem(file_item)
                        if not group_item:
                            group_item = QTreeWidgetItem([group_name])
                            file_item.addChild(group_item)
                        ch_item = QTreeWidgetItem([channel_name])
                        group_item.addChild(ch_item)
                        matched_count += 1

            if file_item:
                self.channel_tree.expandItem(file_item)
                for i in range(file_item.childCount()):
                    self.channel_tree.expandItem(file_item.child(i))

        if matched_count > 0:
            self.status_bar.showMessage(f"搜索: '{search_term}' | 找到 {matched_count} 个结果")
        else:
            self.status_bar.showMessage(f"搜索: '{search_term}' | 未找到匹配项")
            no_item = QTreeWidgetItem(["无匹配项"])
            no_item.setForeground(0, QColor(150, 150, 150))
            self.channel_tree.addTopLevelItem(no_item)

    def _create_right_panel(self):
        panel = QWidget()
        right_splitter = QSplitter(Qt.Vertical)

        self.plot_panel = PlotView(right_splitter, self._on_vertical_lines_changed)
        self.param_panel = ParameterTableView(right_splitter, self._on_parameter_changed)

        right_splitter.addWidget(self.plot_panel)
        right_splitter.addWidget(self.param_panel)
        right_splitter.setChildrenCollapsible(False)
        QTimer.singleShot(100, lambda: right_splitter.setSizes([600, 300]))

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(right_splitter)
        return panel

    def _on_open(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "打开数据文件", "",
            "数据文件 (*.tdms *.xls *.xlsx);;TDMS files (*.tdms);;Excel files (*.xls *.xlsx);;All files (*.*)")
        if file_path:
            self._handle_file_open(file_path)

    def _on_batch_open(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "批量打开数据文件", "",
            "数据文件 (*.tdms *.xls *.xlsx);;TDMS files (*.tdms);;Excel files (*.xls *.xlsx);;All files (*.*)")
        if not file_paths:
            return

        bridge = SignalBridge()
        progress_dialog = ProgressDialog(self, "批量加载", f"正在批量加载 {len(file_paths)} 个文件")
        progress_dialog.setWindowModality(Qt.ApplicationModal)
        bridge.progress_update.connect(progress_dialog.update_progress)
        bridge.load_done.connect(progress_dialog.close_dialog)
        bridge.tree_update.connect(self._update_channel_tree)
        bridge.status_message.connect(self.status_bar.showMessage)
        bridge.show_info.connect(
            lambda t, m: QTimer.singleShot(100, lambda: QMessageBox.information(self, t, m)))

        progress_dialog.show()
        bridge.progress_update.emit(0, f"正在批量加载 {len(file_paths)} 个文件")

        total = len(file_paths)
        success_count = [0]
        error_msgs = []
        self.data_manager._cancel_load = False
        progress_dialog.load_cancelled.connect(lambda: setattr(self.data_manager, '_cancel_load', True))
        progress_dialog.load_cancelled.connect(progress_dialog.close_dialog)

        def worker():
            self.data_manager._last_excluded_count = 0
            self.data_manager._last_load_error = None
            for i, file_path in enumerate(file_paths):
                if self.data_manager._cancel_load:
                    break
                file_name = osp.basename(file_path)
                progress = int((i / total) * 100)
                bridge.progress_update.emit(progress, f"正在加载: {file_name}")
                if file_name in self.data_manager.files_data:
                    continue
                # 统一按扩展名分派（Excel 走 calamine，其余走 TDMS）
                load_ok = self.data_manager.load_file_by_ext(file_path, parent_window=self)
                if load_ok:
                    bridge.tree_update.emit(file_name)
                    success_count[0] += 1
                elif self.data_manager._last_load_error:
                    error_msgs.append(f"{file_name}: {self.data_manager._last_load_error[1]}")
                    self.data_manager._last_load_error = None
            total_excluded = self.data_manager._last_excluded_count
            self.data_manager._last_excluded_count = 0
            bridge.progress_update.emit(100, "批量加载完成")
            if self.data_manager._cancel_load:
                feedback = f"已取消 | 成功加载 {success_count[0]}/{len(file_paths)} 个文件"
            else:
                feedback = f"已成功加载 {success_count[0]}/{total} 个文件"
            if total_excluded > 0:
                feedback += f" | 已排除 {total_excluded} 个通道"
            if error_msgs:
                feedback += " | 加载失败: " + "; ".join(error_msgs[:3])
            # 数据层收集的提示（Excel 依赖缺失/格式问题/排除数量等）以文本回传主线程
            for _level, text in self.data_manager.take_messages()[:3]:
                feedback += " | " + text.replace("\n", " ")
            bridge.status_message.emit(feedback)
            bridge.load_done.emit()

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def _handle_file_open(self, file_path):
        file_name = osp.basename(file_path)
        if file_name in self.data_manager.files_data:
            QMessageBox.information(self, "提示", f"文件 '{file_name}' 已经打开！")
            return
        if self.data_manager.files_data:
            result = self._show_file_open_dialog()
            if result == 0:  # 仅打开新文件
                self.data_manager.clear()
                self.channel_tree.clear()
                self.param_panel.clear()
                self.plot_panel.clear_plot(reset_zoom=True)
            elif result == 2:  # 取消
                return
            # result == 1: 添加新文件

        # Excel (.xls/.xlsx) 试验数据文件：统一用 python-calamine 同步加载
        if self.data_manager.is_excel_path(file_path):
            try:
                success = self.data_manager.load_file_by_ext(file_path, parent_window=self)
            except Exception as e:
                QMessageBox.critical(self, "错误",
                                     f"加载文件失败: {file_name}\n\n{type(e).__name__}: {str(e)}")
                return
            if success:
                self._update_channel_tree(file_name)
                self._update_status_after_load(file_name)
                self.status_bar.showMessage(f"已加载: {file_name}")
            else:
                self.status_bar.showMessage("文件加载失败")
            # 加载过程中的提示/错误（弹窗必须在主线程，数据层只收集不弹窗）
            self._show_data_manager_messages()
            return

        def on_load_finished(loaded_file_path, success):
            if success:
                self._update_channel_tree(osp.basename(loaded_file_path))
                self._update_status_after_load(osp.basename(loaded_file_path))
                self.status_bar.showMessage(f"已加载: {osp.basename(loaded_file_path)}")
            else:
                QMessageBox.critical(self, "错误", f"加载文件失败: {osp.basename(loaded_file_path)}")
                self.status_bar.showMessage("文件加载失败")

        load_tdms_file_with_progress(
            self.data_manager, file_path, parent_window=self,
            on_finish_callback=on_load_finished)

    def _show_file_open_dialog(self):
        """返回 0=仅打开新文件, 1=添加新文件, 2=取消"""
        file_count = len(self.data_manager.files_data)
        current_files = ", ".join(list(self.data_manager.files_data.keys())[:3])
        if file_count > 3:
            current_files += f" 等 {file_count} 个文件"
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("打开文件选项")
        msg_box.setText(f"当前已打开 {file_count} 个文件:\n{current_files}\n\n请选择打开方式:")
        btn_new = msg_box.addButton("仅打开新文件", QMessageBox.ButtonRole.AcceptRole)
        btn_add = msg_box.addButton("添加新文件", QMessageBox.ButtonRole.AcceptRole)
        btn_cancel = msg_box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        msg_box.exec_()
        clicked = msg_box.clickedButton()
        if clicked is btn_new:
            return 0
        elif clicked is btn_add:
            return 1
        return 2

    def _show_data_manager_messages(self):
        """展示数据层收集到的提示/错误信息（只在主线程调用）"""
        messages = self.data_manager.take_messages()
        if not messages:
            return
        errors = [text for level, text in messages if level == 'error']
        infos = [text for level, text in messages if level == 'info']
        if errors:
            QMessageBox.critical(self, "文件加载错误", "\n".join(errors))
        elif infos:
            self.status_bar.showMessage(" | ".join(infos))

    def _update_status_after_load(self, file_name):
        stats = self.data_manager.get_file_stats(file_name)
        status_text = f"已加载: {file_name} | 组数: {stats['groups']} | 通道数: {stats['channels']} | 就绪"
        self.status_bar.showMessage(status_text)

    def _on_effective_value_settings(self):
        dlg = EffectiveValueDialog(self, self.data_manager)
        if dlg.exec_() == QDialog.Accepted:
            method_name, window, show_shadow = dlg.GetSelectedMethod()
            self.data_manager.effective_value_method = method_name
            self.data_manager.effective_value_window = window
            self.data_manager.show_effective_shadow = show_shadow
            self.status_bar.showMessage(f"有效值计算方法: {method_name}")
            self._update_effective_values()
            self.plot_panel.sync_shadow_check()
            self.plot_panel._update_vertical_lines()

    def _on_import_options(self):
        dlg = ImportOptionsDialog(self, self.data_manager)
        result = dlg.exec_()
        changed = False
        if result == QDialog.Accepted:
            dm = self.data_manager
            old_values = (dm.skip_fault_params, dm.skip_reserve_params, dm.skip_predefined_params,
                          dm.skip_standby_params, dm.skip_idle_params, dm.skip_delete_params)
            dlg._save_settings()
            new_values = (dm.skip_fault_params, dm.skip_reserve_params, dm.skip_predefined_params,
                          dm.skip_standby_params, dm.skip_idle_params, dm.skip_delete_params)
            changed = (old_values != new_values)
        if changed and self.data_manager.files_data:
            ret = QMessageBox.question(self, "应用导入选项",
                                       "导入选项已更新。\n\n要重新加载当前文件以应用新的过滤规则吗？",
                                       QMessageBox.Yes | QMessageBox.No)
            if ret == QMessageBox.Yes:
                self._reload_all_files()

    def _reload_all_files(self):
        file_paths = list(self.data_manager.file_paths.values())
        if not file_paths:
            return
        self.data_manager.clear()
        self.channel_tree.clear()
        self.param_panel.clear()
        self.plot_panel.clear_plot(reset_zoom=True)

        bridge = SignalBridge()
        progress_dialog = ProgressDialog(self, "重新加载", f"正在重新加载 {len(file_paths)} 个文件")
        progress_dialog.setWindowModality(Qt.ApplicationModal)
        bridge.progress_update.connect(progress_dialog.update_progress)
        bridge.load_done.connect(progress_dialog.close_dialog)
        bridge.tree_update.connect(self._update_channel_tree)
        bridge.status_message.connect(self.status_bar.showMessage)

        progress_dialog.show()
        total = len(file_paths)
        success_count = [0]
        self.data_manager._cancel_load = False
        progress_dialog.load_cancelled.connect(lambda: setattr(self.data_manager, '_cancel_load', True))
        progress_dialog.load_cancelled.connect(progress_dialog.close_dialog)

        def worker():
            for i, file_path in enumerate(file_paths):
                if self.data_manager._cancel_load:
                    break
                fn = osp.basename(file_path)
                p = int((i / total) * 100)
                bridge.progress_update.emit(p, f"正在加载: {fn}")
                # 与批量加载保持同一分派逻辑，Excel 文件不会被当作 TDMS 丢弃
                if self.data_manager.load_file_by_ext(file_path, parent_window=self):
                    bridge.tree_update.emit(fn)
                    success_count[0] += 1
            bridge.progress_update.emit(100, "重新加载完成")
            feedback = f"已重新加载 {success_count[0]}/{total} 个文件"
            for _level, text in self.data_manager.take_messages()[:3]:
                feedback += " | " + text.replace("\n", " ")
            bridge.status_message.emit(feedback)
            bridge.load_done.emit()

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def _update_effective_values(self):
        if hasattr(self.plot_panel, 'red_line_x') or hasattr(self.plot_panel, 'blue_line_x'):
            self._on_vertical_lines_changed(
                getattr(self.plot_panel, 'red_line_x', None),
                getattr(self.plot_panel, 'blue_line_x', None))

    def _on_channel_activated(self, item):
        if not item:
            return
        parent = item.parent()
        root = self.channel_tree.invisibleRootItem()
        # 顶层节点（文件节点）：展开/折叠
        if parent is None or parent is root:
            idx = self.channel_tree.indexFromItem(item)
            if self.channel_tree.isExpanded(idx):
                self.channel_tree.collapseItem(item)
            else:
                self.channel_tree.expandItem(item)
            return
        # 通道节点（无子节点）
        if item.childCount() == 0:
            self._add_channel_to_grid(item)

    def _add_channel_to_grid(self, item):
        channel_name = item.text(0)
        parent = item.parent()
        if parent is None:
            return
        group_name = parent.text(0)
        file_item = parent.parent()
        if file_item is None:
            return
        file_name = file_item.text(0)
        full_path = f"{file_name}/{group_name}/{channel_name}"
        display_name = self._generate_display_name(channel_name, file_name)

        # 检查是否已存在
        exists = any(
            self.param_panel.grid.item(i, 0) and self.param_panel.grid.item(i, 0).text() == display_name
            for i in range(self.param_panel.grid.rowCount())
        )
        if not exists:
            self.param_panel.add_channel(display_name, full_path)
            self.status_bar.showMessage(f"已选择: {display_name}")
            self._redraw_timer.stop()
            self._plot_selected_channels()

    def _generate_display_name(self, channel_name, file_name):
        if len(self.data_manager.files_data) > 1:
            file_list = list(self.data_manager.files_data.keys())
            file_index = file_list.index(file_name) + 1
            return f"文件{file_index}|{channel_name}"
        return channel_name

    def _on_unload_file(self, file_item):
        file_name = file_item.text(0)
        ret = QMessageBox.question(self, "确认卸载",
                                   f"确定要卸载文件 '{file_name}' 吗？相关的参数将被清除。",
                                   QMessageBox.Yes | QMessageBox.No,
                                   QMessageBox.No)
        if ret == QMessageBox.Yes:
            removed_count = self._remove_channels_from_grid(file_name)
            self.data_manager.unload_file(file_name)
            idx = self.channel_tree.indexOfTopLevelItem(file_item)
            self.channel_tree.takeTopLevelItem(idx)
            self._redraw_timer.stop()
            self._plot_selected_channels()
            status_text = f"已卸载文件: {file_name}"
            if removed_count > 0:
                status_text += f" | 已移除 {removed_count} 个相关参数"
            remaining_files = len(self.data_manager.files_data)
            status_text += f" | 剩余文件: {remaining_files}"
            self.status_bar.showMessage(status_text)

    def _remove_channels_from_grid(self, file_name):
        rows_to_remove = []
        removed_count = 0
        for i in range(self.param_panel.grid.rowCount()):
            item = self.param_panel.grid.item(i, 0)
            if not item or not item.text():
                continue
            if self._is_channel_from_file(item.text(), file_name):
                rows_to_remove.append(i)
        for i in sorted(rows_to_remove, reverse=True):
            item = self.param_panel.grid.item(i, 0)
            if item:
                channel_name = item.text()
                if channel_name in self.param_panel.show_actual_value_channels:
                    self.param_panel.show_actual_value_channels.remove(channel_name)
                if channel_name in self.param_panel.top_channels:
                    self.param_panel.top_channels.remove(channel_name)
                if channel_name in self.param_panel._channel_mapping:
                    del self.param_panel._channel_mapping[channel_name]
            self.param_panel.grid.removeRow(i)
            removed_count += 1
        return removed_count

    def _is_channel_from_file(self, channel_name, file_name):
        if channel_name in self.param_panel._channel_mapping:
            full_path = self.param_panel._channel_mapping[channel_name]
            return full_path.startswith(file_name + "/")
        return False

    def _on_parameter_changed(self):
        self._redraw_timer.start(150)

    def _on_redraw_timer(self):
        self._plot_selected_channels()

    def _on_vertical_lines_changed(self, red_line_x=None, blue_line_x=None):
        self.param_panel.update_vertical_line_values(red_line_x, blue_line_x)

    def _plot_selected_channels(self):
        if not self.param_panel.grid.rowCount():
            self.plot_panel.clear_plot()
            return
        plots_data = []
        parameters = {}
        visible_channels = self.param_panel.get_visible_channels()
        for i in range(self.param_panel.grid.rowCount()):
            item0 = self.param_panel.grid.item(i, 0)
            if not item0 or not item0.text() or item0.text() not in visible_channels:
                continue
            full_path = self.param_panel._get_full_path(item0.text())
            if not full_path:
                continue
            param_info = self._get_channel_parameters(i, item0.text(), full_path)
            if param_info:
                parameters[item0.text()] = param_info
        for display_name, param_info in parameters.items():
            channel_data = self._get_channel_data(param_info['full_path'])
            if channel_data is not None:
                # xls 试验数据使用实际采样时刻作为横轴，其他文件按采样间隔生成
                time_axis = None
                parts = param_info['full_path'].split('/')
                if len(parts) == 3:
                    time_axis = self.data_manager.xls_time_axis.get((parts[0], parts[1]))
                if time_axis is None or len(time_axis) != len(channel_data):
                    time_axis = self._get_time_axis(len(channel_data),
                                                    param_info['sample_time'])
                plots_data.append({'x_data': time_axis, 'y_data': channel_data, 'name': display_name})
        if plots_data:
            show_actual_channels = self.param_panel.get_show_actual_value_channels()
            self.plot_panel.plot(plots_data, parameters, show_actual_channels, self.param_panel.top_channels)
            self.param_panel.update_statistics(plots_data)
            visible_count = len(visible_channels)
            plotted_count = len(plots_data)
            self.status_bar.showMessage(f"可见通道: {visible_count} | 已绘制: {plotted_count} | 就绪")
        else:
            self.plot_panel.clear_plot()

    def _get_channel_parameters(self, row, display_name, full_path):
        try:
            sample_time = float(self.param_panel.grid.item(row, 1).text())
        except (ValueError, AttributeError):
            sample_time = Config.DEFAULT_SAMPLE_TIME
        try:
            linewidth = float(self.param_panel.grid.item(row, 6).text())
        except (ValueError, AttributeError):
            linewidth = Config.DEFAULT_LINEWIDTH
        linestyle_item = self.param_panel.grid.item(row, 5)
        linestyle = linestyle_item.text() if linestyle_item else "实线"
        linestyle_val = Config.LINESTYLE_MAP.get(linestyle, '-')
        legend_item = self.param_panel.grid.item(row, 7)
        legend_name = legend_item.text().strip() if legend_item else ""
        if not legend_name:
            legend_name = display_name.split('|')[1] if '|' in display_name else display_name
        color_item = self.param_panel.grid.item(row, 4)
        color = color_item.text() if color_item else "#1f77b4"
        return {
            'sample_time': sample_time, 'color': color, 'linestyle': linestyle_val,
            'linewidth': linewidth, 'legend_name': legend_name, 'full_path': full_path
        }

    def _get_time_axis(self, n_points, sample_time):
        """按 (点数, 采样间隔) 缓存时间轴

        原先每次重绘都为每个通道新建一个 O(n) 数组（百万点 × 多通道 = 上百 MB
        临时分配），数据未变化时属于纯浪费。
        """
        try:
            sample_time = float(sample_time)
        except (TypeError, ValueError):
            sample_time = Config.DEFAULT_SAMPLE_TIME
        key = (n_points, round(sample_time, 6))
        axis = self._time_axis_cache.get(key)
        if axis is None:
            axis = self._analysis_service.make_time_axis(n_points, sample_time)
            if len(self._time_axis_cache) > 256:
                self._time_axis_cache.clear()
            self._time_axis_cache[key] = axis
        return axis

    def _get_channel_data(self, full_path):
        parts = full_path.split('/')
        if len(parts) == 3:
            file_name, group_name, channel_name = parts
            return self.data_manager.get_channel_data(file_name, group_name, channel_name)
        return None

    def _update_channel_tree(self, file_name):
        if file_name not in self.data_manager.files_data:
            return
        file_item = QTreeWidgetItem([file_name])
        self.channel_tree.addTopLevelItem(file_item)
        for group_name, channels in self.data_manager.files_data[file_name].items():
            group_item = QTreeWidgetItem([group_name])
            file_item.addChild(group_item)
            for channel_name in channels.keys():
                ch_item = QTreeWidgetItem([channel_name])
                group_item.addChild(ch_item)
        self.channel_tree.expandItem(file_item)

    def _rebuild_full_tree(self):
        self.channel_tree.clear()
        if not self.data_manager.files_data:
            return
        for file_name in self.data_manager.files_data.keys():
            self._update_channel_tree(file_name)


# 兼容旧类名
SignalScapeMainWindow = MainWindow
