# -*- coding: utf-8 -*-
"""参数表格面板：通道样式、统计/有效值列展示与右键菜单。"""
import numpy as np

from PySide2.QtCore import Qt, QTimer
from PySide2.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMenu, QMessageBox, QLineEdit,
)

from app.core.config import Config
from app.services.analysis_service import AnalysisService
from app.ui.widgets.delegates import (
    CheckboxDelegate, ColorDelegate, LineStyleDelegate,
)
from app.ui.widgets.popups import (
    ColorPopupWidget, LineStylePopupWidget, LineWidthPopupWidget,
)
from app.ui.widgets.frozen_table import FrozenTableWidget


class ParameterTableView(QWidget):
    """参数表格视图"""

    COLUMNS = [
        "参数名称", "采样间隔(ms)", "绘制曲线", "显示实际值", "曲线颜色",
        "曲线线型", "线宽", "图例名称", "最大值", "最小值", "区域均值",
        "区域最大值", "区域最小值", "红轴数值", "蓝轴数值",
        "红轴有效值", "蓝轴有效值"
    ]
    COL_SIZES = [120, 70, 50, 55, 50, 50, 45, 120, 55, 55, 55, 55, 55, 55, 55, 55, 55]

    def __init__(self, parent, on_parameter_changed_callback):
        super().__init__(parent)
        self.on_parameter_changed = on_parameter_changed_callback
        self.show_actual_value_channels = set()
        self.top_channels = set()
        self._channel_mapping = {}
        self._suppress_redraw = False
        self._next_color_index = 0

        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self._auto_resize_columns)

        self._create_ui()

    def _create_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 0, 0, 0)

        self.grid = FrozenTableWidget(0, len(self.COLUMNS))
        self.grid.setHorizontalHeaderLabels(self.COLUMNS)
        self.grid.setAlternatingRowColors(True)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SingleSelection)
        # 显示行号列（行表头）：每一行前显示行号
        vh = self.grid.verticalHeader()
        vh.setVisible(True)
        vh.setSectionResizeMode(QHeaderView.Fixed)
        vh.setFixedWidth(42)
        vh.setDefaultAlignment(Qt.AlignCenter)
        self.grid.setCornerButtonEnabled(True)
        self.grid.setDefaultRowHeight(30)
        self.grid.setShowGrid(True)

        # 设置初始列宽（稍后由 resizeEvent 按比例重新分配）
        for i, size in enumerate(self.COL_SIZES):
            self.grid.setColumnWidth(i, size)
        self.grid.horizontalHeader().setStretchLastSection(False)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)

        # 延迟一次自动调整列宽（等待窗口布局完成）
        QTimer.singleShot(100, self._auto_resize_columns)

        # 设置特殊列委托
        self.grid.setItemDelegateForColumn(2, CheckboxDelegate(self.grid))
        self.grid.setItemDelegateForColumn(3, CheckboxDelegate(self.grid))
        self.grid.setItemDelegateForColumn(4, ColorDelegate(self.grid))
        self.grid.setItemDelegateForColumn(5, LineStyleDelegate(self.grid))

        # 线宽列使用 QComboBox 编辑器（通过 setCellWidget 或委托）
        # 为简化，使用普通文本编辑 + 下拉选项
        # 统计列设为只读（通过 Flags）
        self.grid.itemChanged.connect(self._on_cell_changed)
        self.grid.cellDoubleClicked.connect(self._on_cell_double_click)
        self.grid.cellClicked.connect(self._on_cell_left_click)
        self.grid.customContextMenuRequested.connect(self._on_context_menu)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)

        # 冻结参数名称列（第0列），默认不生效，可由右键菜单开启
        self.grid.setFrozenColumnCount(0)
        # 冻结视图也支持右键菜单
        frozen_view = self.grid.frozenView()
        frozen_view.setContextMenuPolicy(Qt.CustomContextMenu)
        frozen_view.customContextMenuRequested.connect(self._on_frozen_context_menu)

        # 表头右键菜单 - 列显示设置
        self.grid.horizontalHeader().setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.horizontalHeader().customContextMenuRequested.connect(self._on_header_context_menu)

        layout.addWidget(self.grid)

    def resizeEvent(self, event):
        """窗口尺寸变化时，按比例自动分配所有列宽，确保全部显示"""
        super().resizeEvent(event)
        self._resize_timer.start(80)

    def _auto_resize_columns(self):
        """按 COL_SIZES 比例分配列宽，使所有可见列都能在可见区域显示"""
        total_width = self.grid.viewport().width()
        if total_width <= 0:
            return
        # 只计算可见列的比例
        visible_cols = [(i, s) for i, s in enumerate(self.COL_SIZES) if not self.grid.isColumnHidden(i)]
        if not visible_cols:
            return
        total_ratio = sum(s for _, s in visible_cols)
        scrollbar_w = 20  # 预留垂直滚动条宽度
        available = total_width - scrollbar_w
        if available <= 0:
            return
        for i, ratio in visible_cols:
            w = int(available * ratio / total_ratio)
            self.grid.setColumnWidth(i, max(w, 40))  # 最小宽度 40

    def _on_header_context_menu(self, pos):
        """表头右键 - 列显示设置"""
        header = self.grid.horizontalHeader()
        self._show_column_settings_menu(header.viewport().mapToGlobal(pos))

    def _show_column_settings_menu(self, global_pos):
        """显示列设置菜单，可勾选要显示的列"""
        menu = QMenu(self)
        show_all = menu.addAction("显示所有列")
        auto_fit = menu.addAction("宽度适应")
        freeze_action = menu.addAction("冻结参数名称列")
        freeze_action.setCheckable(True)
        freeze_action.setChecked(self.grid.frozenColumnCount() > 0)
        menu.addSeparator()
        col_actions = {}
        for col, name in enumerate(self.COLUMNS):
            act = menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(not self.grid.isColumnHidden(col))
            col_actions[col] = act
        chosen = menu.exec_(global_pos)
        if chosen == show_all:
            for col in range(len(self.COLUMNS)):
                self.grid.setColumnHidden(col, False)
            self._auto_resize_columns()
        elif chosen == auto_fit:
            self.grid.resizeColumnsToContents()
            for i in range(self.grid.columnCount()):
                if not self.grid.isColumnHidden(i):
                    self.grid.setColumnWidth(i, max(self.grid.columnWidth(i), 50))
        elif chosen == freeze_action:
            self.grid.setFrozenColumnCount(1 if freeze_action.isChecked() else 0)
        elif chosen is not None:
            for col, act in col_actions.items():
                if act == chosen:
                    self.grid.setColumnHidden(col, not act.isChecked())
                    break
            self._auto_resize_columns()

    def _on_context_menu(self, pos):
        item = self.grid.itemAt(pos)
        global_pos = self.grid.viewport().mapToGlobal(pos)
        if item:
            row = item.row()
            self._show_cell_menu(row, global_pos)
        else:
            self._show_blank_area_menu(global_pos)

    def _on_frozen_context_menu(self, pos):
        """冻结列右键菜单 - 转发到单元格菜单"""
        view = self.grid.frozenView()
        index = view.indexAt(pos)
        if index.isValid():
            row = index.row()
            global_pos = view.viewport().mapToGlobal(pos)
            self._show_cell_menu(row, global_pos)

    def _show_blank_area_menu(self, global_pos):
        menu = QMenu(self)
        clear_action = menu.addAction("清除全部参数")
        menu.addSeparator()
        col_setting_action = menu.addAction("列显示设置...")
        menu.addSeparator()
        refresh_action = menu.addAction("刷新表格")
        action = menu.exec_(global_pos)
        if action == clear_action:
            self._on_clear_all_parameters()
        elif action == col_setting_action:
            self._show_column_settings_menu(global_pos)
        elif action == refresh_action:
            self._on_refresh_grid()

    def _show_cell_menu(self, row, global_pos):
        channel_name_item = self.grid.item(row, 0)
        if not channel_name_item:
            return
        channel_name = channel_name_item.text()
        menu = QMenu(self)
        is_top_display = channel_name in self.top_channels
        top_text = "✓ 置顶图层" if is_top_display else "置顶图层"
        top_action = menu.addAction(top_text)
        menu.addSeparator()
        remove_action = menu.addAction("取消绘制")
        action = menu.exec_(global_pos)
        if action == top_action:
            self._on_toggle_top_display(row)
        elif action == remove_action:
            self._on_remove_channel(row)

    def _get_next_color(self):
        if not Config.COLOR_PALETTE:
            return "#FF0000"
        color = Config.COLOR_PALETTE[self._next_color_index]
        self._next_color_index = (self._next_color_index + 1) % len(Config.COLOR_PALETTE)
        return color

    def _on_clear_all_parameters(self):
        if self.grid.rowCount() > 0:
            ret = QMessageBox.question(self, "确认清除",
                                       "确定要清除所有参数吗？此操作不可撤销！",
                                       QMessageBox.Yes | QMessageBox.No,
                                       QMessageBox.No)
            if ret == QMessageBox.Yes:
                self.clear()
                if self.on_parameter_changed:
                    self.on_parameter_changed()
                main_frame = self.window()
                if hasattr(main_frame, 'status_bar'):
                    main_frame.status_bar.showMessage("已清除所有参数")
        else:
            QMessageBox.information(self, "提示", "参数表格中没有任何参数可清除")

    def _on_refresh_grid(self):
        self.grid.viewport().update()
        main_frame = self.window()
        if hasattr(main_frame, 'status_bar'):
            main_frame.status_bar.showMessage("表格已刷新")

    def add_channel(self, display_name, full_path=None):
        row = self.grid.rowCount()
        self.grid.insertRow(row)
        next_color = self._get_next_color()
        legend_default = display_name.split('|')[1] if '|' in display_name else display_name

        items = [
            display_name, "20", "1", "0", next_color,
            Config.LINESTYLE_CHOICES[0], Config.LINEWIDTH_CHOICES[0], legend_default,
            "", "", "", "", "", "", "", "", ""
        ]
        for col, text in enumerate(items):
            item = QTableWidgetItem(text)
            if col in (0, 8, 9, 10, 11, 12, 13, 14, 15, 16):
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            if col in (2, 3, 4, 5, 6):
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            # 居中对齐
            if col in (1, 6):
                item.setTextAlignment(Qt.AlignCenter)
            # 右对齐（统计列：最大值、最小值及其后所有列）
            if col >= 8:
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.grid.setItem(row, col, item)

        if full_path:
            self._channel_mapping[display_name] = full_path
        self.grid.scrollToItem(self.grid.item(row, 0))
        main_frame = self.window()
        if hasattr(main_frame, 'status_bar'):
            main_frame.status_bar.showMessage(f"已添加参数: {display_name} | 颜色: {next_color}")
        if self.on_parameter_changed:
            self.on_parameter_changed()

    def get_visible_channels(self):
        result = set()
        for i in range(self.grid.rowCount()):
            item0 = self.grid.item(i, 0)
            item2 = self.grid.item(i, 2)
            if item0 and item0.text() and item2 and item2.text() == "1":
                result.add(item0.text())
        return result

    def get_show_actual_value_channels(self):
        result = set()
        for i in range(self.grid.rowCount()):
            item0 = self.grid.item(i, 0)
            item3 = self.grid.item(i, 3)
            if item0 and item0.text() and item3 and item3.text() == "1":
                result.add(item0.text())
        return result

    def _get_full_path(self, display_name):
        return self._channel_mapping.get(display_name)

    def clear(self):
        self.grid.setRowCount(0)
        self.show_actual_value_channels.clear()
        self.top_channels.clear()
        self._channel_mapping.clear()
        self._next_color_index = 0

    def _on_cell_changed(self, item):
        if self._suppress_redraw:
            return
        row, col = item.row(), item.column()
        if col == 1:
            new_value = item.text()
            name_item = self.grid.item(row, 0)
            if name_item:
                full_path = self._get_full_path(name_item.text())
                if full_path:
                    file_name = full_path.split('/')[0]
                    for i in range(self.grid.rowCount()):
                        if i == row:
                            continue
                        other_name_item = self.grid.item(i, 0)
                        if other_name_item:
                            other_full = self._get_full_path(other_name_item.text())
                            if other_full and other_full.split('/')[0] == file_name:
                                self._suppress_redraw = True
                                other_item = self.grid.item(i, 1)
                                if other_item:
                                    other_item.setText(new_value)
                                self._suppress_redraw = False
        if self.on_parameter_changed:
            self.on_parameter_changed()

    def _on_cell_left_click(self, row, col):
        if col in (2, 3):
            item = self.grid.item(row, col)
            if item:
                current = item.text()
                new_value = "1" if current != "1" else "0"
                self._suppress_redraw = True
                item.setText(new_value)
                self._suppress_redraw = False
                self.grid.viewport().update()
                if self.on_parameter_changed:
                    self.on_parameter_changed()
        elif col == 4:
            self._show_color_popup(row, col)
        elif col == 5:
            self._show_linestyle_popup(row, col)
        elif col == 6:
            self._show_linewidth_popup(row, col)

    def _show_color_popup(self, row, col):
        self._show_cell_popup(row, col,
                              ColorPopupWidget(self.grid, Config.COLOR_PALETTE),
                              'color_selected',
                              lambda hex_code: self._apply_cell_text(row, col, hex_code))

    def _show_linestyle_popup(self, row, col):
        self._show_cell_popup(row, col,
                              LineStylePopupWidget(self.grid),
                              'style_selected',
                              lambda style_name: self._apply_cell_text(row, col, style_name))

    def _show_linewidth_popup(self, row, col):
        self._show_cell_popup(row, col,
                              LineWidthPopupWidget(self.grid),
                              'width_selected',
                              lambda lw: self._apply_cell_text(row, col, lw))

    def _apply_cell_text(self, row, col, text):
        """写入单元格文本并触发一次重绘（写入期间抑制重入）"""
        item = self.grid.item(row, col)
        if item is None:
            return
        self._suppress_redraw = True
        try:
            item.setText(text)
        finally:
            self._suppress_redraw = False
        if self.on_parameter_changed:
            self.on_parameter_changed()

    def _show_cell_popup(self, row, col, popup, signal_name, apply_fn):
        """单元格下拉弹窗的公共逻辑：定位到单元格下方并居中显示"""
        if self.grid.item(row, col) is None:
            return
        getattr(popup, signal_name).connect(apply_fn)
        rect = self.grid.visualRect(self.grid.model().index(row, col))
        pos = self.grid.viewport().mapToGlobal(rect.center())
        popup.move(pos.x() - popup.width() // 2, pos.y() + rect.height() // 2 + 4)
        popup.show()

    def _on_toggle_top_display(self, row):
        item = self.grid.item(row, 0)
        if not item:
            return
        channel_name = item.text()
        if channel_name in self.top_channels:
            self.top_channels.remove(channel_name)
        else:
            self.top_channels.add(channel_name)
        if self.on_parameter_changed:
            self.on_parameter_changed()

    def _on_remove_channel(self, row):
        item = self.grid.item(row, 0)
        if not item:
            return
        channel_name = item.text()
        if channel_name in self.show_actual_value_channels:
            self.show_actual_value_channels.remove(channel_name)
        if channel_name in self.top_channels:
            self.top_channels.remove(channel_name)
        if channel_name in self._channel_mapping:
            del self._channel_mapping[channel_name]
        self.grid.removeRow(row)
        if self.on_parameter_changed:
            self.on_parameter_changed()

    def update_statistics(self, plots_data):
        channel_data_map = {pd['name']: pd for pd in plots_data}
        for i in range(self.grid.rowCount()):
            item = self.grid.item(i, 0)
            if not item or not item.text() or item.text() not in channel_data_map:
                continue
            y_data = channel_data_map[item.text()]['y_data']
            max_val, min_val = np.max(y_data), np.min(y_data)
            self._set_cell(i, 8, f"{float(max_val):.4f}")
            self._set_cell(i, 9, f"{float(min_val):.4f}")

    def _set_cell(self, row, col, text):
        self._suppress_redraw = True
        item = self.grid.item(row, col)
        if item:
            item.setText(text)
        else:
            new_item = QTableWidgetItem(text)
            new_item.setFlags(new_item.flags() & ~Qt.ItemIsEditable)
            if col >= 8:
                new_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.grid.setItem(row, col, new_item)
        self._suppress_redraw = False

    def update_vertical_line_values(self, red_line_x, blue_line_x):
        main_frame = self.window()
        if not hasattr(main_frame, 'plot_panel'):
            return
        plot_panel = main_frame.plot_panel
        for i in range(self.grid.rowCount()):
            item = self.grid.item(i, 0)
            if not item or not item.text():
                continue
            channel_name = item.text()
            for col in range(10, 13):
                self._set_cell(i, col, "")
            if red_line_x is not None:
                red_value = self._get_original_value(plot_panel, channel_name, red_line_x)
                self._set_cell(i, 13, red_value)
                red_effective = self._calculate_effective_value(plot_panel, channel_name, red_line_x)
                self._set_cell(i, 15, red_effective)
            else:
                self._set_cell(i, 13, "")
                self._set_cell(i, 15, "")
            if blue_line_x is not None:
                blue_value = self._get_original_value(plot_panel, channel_name, blue_line_x)
                self._set_cell(i, 14, blue_value)
                blue_effective = self._calculate_effective_value(plot_panel, channel_name, blue_line_x)
                self._set_cell(i, 16, blue_effective)
            else:
                self._set_cell(i, 14, "")
                self._set_cell(i, 16, "")
            if red_line_x is not None and blue_line_x is not None:
                region_start, region_end = sorted([red_line_x, blue_line_x])
                region_stats = self._get_region_statistics(plot_panel, channel_name, region_start, region_end)
                if region_stats:
                    self._set_cell(i, 10, f"{float(region_stats['mean']):.4f}")
                    self._set_cell(i, 11, f"{float(region_stats['max']):.4f}")
                    self._set_cell(i, 12, f"{float(region_stats['min']):.4f}")

    def _calculate_effective_value(self, plot_panel, channel_name, line_x):
        main_frame = self.window()
        window_size = getattr(main_frame.data_manager, 'effective_value_window', 5.0)
        value = AnalysisService.calc_effective_value(
            getattr(plot_panel, 'original_data', {}),
            channel_name, line_x, window_size, decimals=4)
        return value if value is not None else "N/A"

    def _get_region_statistics(self, plot_panel, channel_name, start_x, end_x):
        return AnalysisService.get_region_statistics(
            getattr(plot_panel, 'original_data', {}), channel_name, start_x, end_x)

    def _get_original_value(self, plot_panel, channel_name, time_x):
        return AnalysisService.get_original_value(
            getattr(plot_panel, 'original_data', {}), channel_name, time_x)

    def _on_cell_double_click(self, row, col):
        # 可编辑列：采样间隔(1)、图例名称(7) — 线宽(6) 为下拉选择
        if col not in (1, 7):
            return
        item = self.grid.item(row, col)
        if item:
            item.setFlags(item.flags() | Qt.ItemIsEditable)
            # 居中对齐采样间隔
            if col == 1:
                item.setTextAlignment(Qt.AlignCenter)
            self.grid.editItem(item)
            if col == 1:
                def _align_editor():
                    editor = self.grid.viewport().findChild(QLineEdit)
                    if editor:
                        editor.setAlignment(Qt.AlignCenter)
                QTimer.singleShot(0, _align_editor)


# 兼容旧类名
ParameterGridPanel = ParameterTableView
