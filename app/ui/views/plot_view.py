# -*- coding: utf-8 -*-
"""表示层绘图视图：Matplotlib 画布、曲线绘制、红蓝竖直线与数据录取线交互。

数值计算委托 AnalysisService，导出委托 ExportService。
"""
import logging
import os.path as osp
from collections import OrderedDict

import numpy as np

from PySide2.QtCore import QTimer, QUrl
from PySide2.QtGui import QDesktopServices
from PySide2.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QCheckBox, QMessageBox, QFileDialog, QDialog, QButtonGroup,
)

from app.core.config import Config
from app.services.analysis_service import AnalysisService
from app.services.export_service import ExportService
from matplotlib.patches import Rectangle

from app.ui.theme import Figure, FigureCanvas
from app.ui.dialogs.save_image import SaveImageDialog

logger = logging.getLogger("SignalScape")


class PlotView(QWidget):
    """Matplotlib 绘图视图"""

    def __init__(self, parent, on_vertical_lines_changed_callback):
        super().__init__(parent)
        self._analysis_service = AnalysisService()
        self._export_service = ExportService()
        self.on_vertical_lines_changed = on_vertical_lines_changed_callback

        self.current_plots = {}
        self.original_data = {}
        self.red_line = None
        self.blue_line = None
        self.red_line_x = None
        self.blue_line_x = None
        self.red_shadow = None
        self.blue_shadow = None
        self.span_selector = None
        self.dragging = None
        # 鼠标拖拽缩放模式（互斥）：'x' 横轴缩放 / 'y' 纵轴缩放 / 'box' 框选放大
        self.zoom_mode = 'x'
        self.zoom_mode_buttons = {}
        self._zoom_drag = None
        self._zoom_rect = None
        # 坐标轴临时锁定：拖拽缩放后记录范围，重绘保持；双击绘图区解除
        self._axis_lock = None
        # 数据录取竖直线（紫色，可多条，可拖动）
        self.record_lines = []      # [{'x': float}, ...]
        self.record_artists = []    # 当前绘制的artist引用
        self.dragging_record = None
        self.right_axes_dict = {}
        self.x_max = Config.DEFAULT_WINDOW_DURATION
        self.crosshair_v = None
        self.crosshair_h = None
        self.crosshair_text = None

        # 降采样结果缓存：数据未变化时避免每次重绘重复计算
        self._downsample_cache = OrderedDict()
        # 各通道绘制数据的数值范围（全量口径，供 Y 轴自动缩放使用）
        self._plot_y_limits = {}
        # 拖拽过程中的合并刷新定时器（避免每个鼠标事件都做全量统计）
        self._drag_timer = QTimer(self)
        self._drag_timer.setSingleShot(True)
        self._drag_timer.timeout.connect(self._flush_drag_update)

        self._create_ui()
        self._setup_event_bindings()

    def _create_ui(self):
        self.figure = Figure(figsize=(10, 6), dpi=120)
        self.axes = self.figure.add_subplot(111)
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setParent(self)

        toolbar_panel = self._create_toolbar()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(toolbar_panel)
        layout.addWidget(self.canvas, 1)

    def _create_toolbar(self):
        panel = QWidget(self)
        panel.setStyleSheet("""
            QWidget { background-color: #ffffff; border-bottom: 1px solid #e0e4ea; }
            QLabel { border: none; background: transparent; color: #4a5568; }
            QCheckBox { border: none; background: transparent; color: #4a5568; spacing: 4px; }
            QCheckBox::indicator { width: 16px; height: 16px; border-radius: 3px; border: 1.5px solid #c4cbd8; }
            QCheckBox::indicator:checked { background-color: #4a6cf7; border-color: #4a6cf7; }
            QCheckBox::indicator:hover { border-color: #4a6cf7; }
            QPushButton#tool_btn { background-color: transparent; color: #4a5568; border: 1px solid #c4cbd8; border-radius: 5px; font-size: 13px; padding: 5px 10px; font-weight: 500; }
            QPushButton#tool_btn:hover { background-color: #e8f0fe; color: #4a6cf7; border-color: #4a6cf7; }
            QPushButton#tool_btn:checked { background-color: #e8f0fe; color: #4a6cf7; border-color: #4a6cf7; font-weight: 600; }
        """)
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(6)
        # 绘图区工具栏（导出数据/保存图像按钮区域）
        panel.setFixedHeight(45)

        # 工具按钮
        tools = [("导出数据", self.on_export_data),
                 ("保存图像", self.on_save_image),
                 ("导出有效值", self.on_export_effective_values)]
        for label, handler in tools:
            btn = QPushButton(label)
            btn.setObjectName("tool_btn")
            btn.clicked.connect(handler)
            layout.addWidget(btn)

        # 缩放模式（互斥按钮）：横轴缩放 / 纵轴缩放 / 框选放大
        layout.addSpacing(8)
        layout.addWidget(QLabel("缩放:"))
        self._zoom_button_group = QButtonGroup(self)
        self._zoom_button_group.setExclusive(True)
        for mode, label, tip in (
                ('x', '横轴缩放', '鼠标拖拽缩放：按住左键横向拖动，按框选时间范围缩放横轴'),
                ('y', '纵轴缩放', '鼠标拖拽缩放：按住左键纵向拖动，按框选数值范围缩放纵轴'),
                ('box', '框选放大', '鼠标拖拽缩放：按住左键拖出矩形，同时缩放横轴与纵轴')):
            zoom_btn = QPushButton(label)
            zoom_btn.setObjectName("tool_btn")
            zoom_btn.setCheckable(True)
            zoom_btn.setToolTip(tip)
            zoom_btn.clicked.connect(lambda checked=False, m=mode: self.set_zoom_mode(m))
            self._zoom_button_group.addButton(zoom_btn)
            self.zoom_mode_buttons[mode] = zoom_btn
            layout.addWidget(zoom_btn)
        self.zoom_mode_buttons['x'].setChecked(True)

        layout.addStretch()

        # 窗口时长
        layout.addWidget(QLabel("窗口时长(s):"))
        self.window_duration = QLineEdit("10.0")
        self.window_duration.setFixedWidth(90)
        self.window_duration.returnPressed.connect(self._on_window_duration_changed)
        self.window_duration.editingFinished.connect(self._on_window_duration_changed)
        layout.addWidget(self.window_duration)

        layout.addSpacing(10)

        # 竖直线控制
        layout.addWidget(QLabel("竖直线:"))
        self.red_line_check = QCheckBox("红色")
        self.red_line_check.setChecked(False)
        self.red_line_check.stateChanged.connect(self._on_red_line_toggle)
        layout.addWidget(self.red_line_check)
        self.blue_line_check = QCheckBox("蓝色")
        self.blue_line_check.setChecked(False)
        self.blue_line_check.stateChanged.connect(self._on_blue_line_toggle)
        layout.addWidget(self.blue_line_check)

        # 数据录取按钮（数值线右侧）
        self.record_btn = QPushButton("数据录取")
        self.record_btn.setObjectName("tool_btn")
        self.record_btn.setToolTip("在曲线绘制区域添加一条数据录取竖直线（紫色，可鼠标拖动）")
        self.record_btn.clicked.connect(self._on_add_record_line)
        layout.addWidget(self.record_btn)

        self.delete_record_btn = QPushButton("删除录取线")
        self.delete_record_btn.setObjectName("tool_btn")
        self.delete_record_btn.setToolTip("删除最后添加的数据录取竖直线（可连续点击删除多条）")
        self.delete_record_btn.clicked.connect(self._on_delete_record_line)
        layout.addWidget(self.delete_record_btn)

        layout.addSpacing(6)
        self.show_shadow_check = QCheckBox("有效值阴影")
        self.show_shadow_check.setToolTip("选中后，红蓝竖直线两侧会显示半透明阴影区域")
        self.show_shadow_check.stateChanged.connect(self._on_shadow_toggle)
        layout.addWidget(self.show_shadow_check)

        return panel

    def _on_shadow_toggle(self, state):
        main_frame = self.window()
        if hasattr(main_frame, 'data_manager'):
            main_frame.data_manager.show_effective_shadow = bool(state)
            self._update_vertical_lines()

    def sync_shadow_check(self):
        main_frame = self.window()
        if hasattr(main_frame, 'data_manager'):
            self.show_shadow_check.setChecked(main_frame.data_manager.show_effective_shadow)

    def _setup_event_bindings(self):
        self.canvas.mpl_connect('button_press_event', self._on_mouse_press)
        self.canvas.mpl_connect('motion_notify_event', self._on_mouse_motion)
        self.canvas.mpl_connect('button_release_event', self._on_mouse_release)
        self.canvas.mpl_connect('button_press_event', self._on_navigation)
        self.canvas.mpl_connect('scroll_event', self._on_scroll)

    def plot(self, plots_data, parameters, show_actual_value_channels=None, top_channels=None):
        if show_actual_value_channels is None:
            show_actual_value_channels = set()
        if top_channels is None:
            top_channels = set()

        # 空通道直接跳过：否则后续 np.min 会因空数组抛 ValueError
        plots_data = [pd for pd in plots_data
                      if pd.get('y_data') is not None and len(pd['y_data']) > 0]
        self._clear_plot()
        if not plots_data:
            self._finalize_plot()
            return

        if len(plots_data) == 1:
            y_raw = plots_data[0]['y_data']
            if len(y_raw) and np.min(y_raw) == np.max(y_raw) and plots_data[0]['name'] not in show_actual_value_channels:
                show_actual_value_channels.add(plots_data[0]['name'])

        self._prepare_plot_data(plots_data, parameters, show_actual_value_channels, top_channels)
        self._setup_plot_appearance()
        self._auto_scale_y()
        self.axes.set_xlim(0, self.x_max)
        for right_ax in self.right_axes_dict.values():
            right_ax.set_xlim(0, self.x_max)
        if self._axis_lock:
            # 缩放锁定期间重绘（增删参数、调整颜色/线型/线宽等）保持锁定坐标不变
            self._apply_axis_lock()
        # 竖直线与录取线只修改 artist，最后由 _finalize_plot 统一绘制一次
        self._update_vertical_lines(draw=False, sync_record_lines=False)
        self._update_record_lines()
        self._finalize_plot()

    def _clear_plot(self):
        self.axes.clear()
        for ax in self.right_axes_dict.values():
            ax.remove()
        self.right_axes_dict.clear()
        self.current_plots.clear()
        self.original_data.clear()
        self.crosshair_v = None
        self.crosshair_h = None
        self.crosshair_text = None
        self.red_shadow = None
        self.blue_shadow = None
        # 重置数据录取线artist引用（axes.clear() 已删除原对象，录取线位置保留）
        self.record_artists = []
        self._downsample_cache.clear()
        self._plot_y_limits.clear()
        self._zoom_rect = None
        self._zoom_drag = None

    def _prepare_plot_data(self, plots_data, parameters, show_actual_value_channels, top_channels):
        max_x = max((np.max(pd['x_data']) for pd in plots_data if len(pd['x_data']) > 0),
                    default=0)
        if max_x > 0:
            self.window_duration.setText(f"{max_x:.2f}")
            self.x_max = max_x
        else:
            self.x_max = Config.DEFAULT_WINDOW_DURATION

        normal_plots, top_plots = [], []
        for plot_data in plots_data:
            plot_info = self._create_plot_info(plot_data, parameters, show_actual_value_channels, top_channels)
            if plot_info is None:  # 空通道
                continue
            if plot_info['is_top']:
                top_plots.append(plot_info)
            else:
                normal_plots.append(plot_info)
        self._draw_plots(normal_plots + top_plots, parameters, show_actual_value_channels)


    @staticmethod
    def _downsample(x, y, threshold=None):
        """LTTB 降采样（委托 AnalysisService.downsample）"""
        return AnalysisService.downsample(x, y, threshold)


    def _downsample_for(self, x, y, threshold=None):
        """带缓存的降采样：同一份数据在多次重绘之间复用结果

        原先每次重绘（改线宽、勾选、缩放）都要对全部通道重跑一遍 O(n) 计算，
        数据本身没变化时属于纯浪费。
        """
        if threshold is None:
            threshold = Config.DOWNSAMPLE_THRESHOLD
        if len(x) <= threshold:
            return x, y
        key = (id(x), id(y), len(x), threshold)
        cached = self._downsample_cache.get(key)
        if cached is not None:
            return cached
        result = self._downsample(x, y, threshold)
        self._downsample_cache[key] = result
        while len(self._downsample_cache) > 64:
            self._downsample_cache.popitem(last=False)
        return result

    def _create_plot_info(self, plot_data, parameters, show_actual_value_channels, top_channels):
        name = plot_data['name']
        simple_name = self._extract_simple_name(name)
        self.original_data[name] = {'x': plot_data['x_data'], 'y': plot_data['y_data']}
        param = parameters.get(name, {})
        color = param.get('color', '#1f77b4')
        linestyle = param.get('linestyle', '-')
        linewidth = float(param.get('linewidth', Config.DEFAULT_LINEWIDTH))
        legend_name = param.get('legend_name', simple_name)
        show_actual = name in show_actual_value_channels
        is_top = name in top_channels
        y_raw = plot_data['y_data']
        if len(y_raw) == 0:
            return None
        # 先剔除 NaN/inf，避免极值计算被污染（全 NaN 时退化为 0~1）
        finite = np.isfinite(y_raw)
        if np.any(finite):
            y_min, y_max = float(np.min(y_raw[finite])), float(np.max(y_raw[finite]))
        else:
            y_min, y_max = 0.0, 1.0
        is_constant = (y_max == y_min)
        # 逐通道决定量纲：勾选「显示实际值」的用真实值（画在右轴），
        # 其余始终归一化到 0~100，避免一个通道的勾选影响其他通道。
        if show_actual:
            y_data = y_raw
        elif is_constant:
            y_data = np.full_like(y_raw, 100.0)
        else:
            y_data = (y_raw - y_min) / (y_max - y_min) * 100
        # 记录绘制数据的真实范围（全量口径），供 _auto_scale_y 使用
        self._plot_y_limits[name] = (float(np.min(y_data)), float(np.max(y_data)))
        return {
            'x_data': plot_data['x_data'], 'y_data': y_data, 'name': name,
            'display_name': simple_name, 'legend_name': legend_name,
            'color': color, 'linestyle': linestyle, 'linewidth': linewidth,
            'show_actual': show_actual, 'is_top': is_top,
            'original_data': plot_data['y_data'], 'is_constant': (y_max == y_min)
        }

    def _draw_plots(self, plots, parameters, show_actual_value_channels):
        for plot_info in plots:
            if not plot_info['show_actual']:
                line = self._draw_single_plot(plot_info)
                if line:
                    self.current_plots[plot_info['name']] = line
        self._create_right_axes(parameters, show_actual_value_channels)

    def _create_right_axes(self, parameters, show_actual_value_channels):
        # 勾选「显示实际值」的通道独立使用右侧 Y 轴，其余通道仍走百分比左轴
        actual_value_channels = [
            name for name in parameters.keys()
            if name in show_actual_value_channels
        ]
        for i, channel_name in enumerate(actual_value_channels):
            if channel_name not in self.original_data:
                continue
            right_ax = self.axes.twinx()
            offset = 60 * (i + 1)
            right_ax.spines['right'].set_position(('outward', offset))
            color = parameters[channel_name].get('color', '#1f77b4')
            right_ax.spines['right'].set_color(color)
            right_ax.tick_params(axis='y', colors=color)
            right_ax.yaxis.label.set_color(color)
            simple_name = self._extract_simple_name(channel_name)
            legend_name = parameters[channel_name].get('legend_name', simple_name)
            right_ax.set_ylabel(legend_name, fontsize=8)
            right_ax.set_xlim(self.axes.get_xlim())
            self.right_axes_dict[channel_name] = right_ax
            self._draw_actual_value(right_ax, channel_name, parameters)

    def _draw_actual_value(self, right_ax, channel_name, parameters):
        channel_data = self.original_data[channel_name]
        param = parameters[channel_name]
        color = param.get('color', '#1f77b4')
        linestyle = param.get('linestyle', '-')
        linewidth = float(param.get('linewidth', Config.DEFAULT_LINEWIDTH))
        main_frame = self.window()
        is_top = channel_name in getattr(main_frame.param_panel, 'top_channels', set())
        zorder = 10 if is_top else 1
        simple_name = self._extract_simple_name(channel_name)
        legend_name = param.get('legend_name', simple_name)
        label = f"{legend_name} 实际值"
        line, = right_ax.plot(*self._downsample_for(channel_data['x'], channel_data['y']),
                              label=label, color=color, linestyle=linestyle,
                              linewidth=linewidth, zorder=zorder)
        self.current_plots[channel_name] = line

    def _draw_single_plot(self, plot_info):
        zorder = 10 if plot_info['is_top'] else 1
        x_data, y_data = self._downsample_for(plot_info['x_data'], plot_info['y_data'])
        line, = self.axes.plot(
            x_data, y_data,
            label=f"{plot_info['legend_name']}",
            color=plot_info['color'], linestyle=plot_info['linestyle'],
            linewidth=plot_info['linewidth'], zorder=zorder
        )
        return line

    def _setup_plot_appearance(self):
        self.axes.set_xlabel('时间 (s)', fontsize=Config.FONT_AXIS_LABEL)
        percent_channels = [n for n in self.current_plots if n not in self.right_axes_dict]
        self.axes.set_ylabel('百分比 (%)' if percent_channels else '数值',
                             fontsize=Config.FONT_AXIS_LABEL)
        self.axes.grid(True, alpha=0.3)
        if self.current_plots:
            lines = list(self.current_plots.values())
            labels = [line.get_label() for line in lines]
            legend = self.axes.legend(lines, labels, loc='upper right',
                                      fontsize=Config.FONT_LEGEND)
            for leg_line in legend.get_lines():
                leg_line.set_linewidth(1.0)

    def _finalize_plot(self):
        self.figure.tight_layout(pad=1.0)
        self.canvas.draw()

    # 最近采样点查找：委托分析服务
    _nearest_index = staticmethod(AnalysisService.nearest_index)

    def _extract_simple_name(self, display_name):
        return AnalysisService.extract_simple_name(display_name)

    def _on_window_duration_changed(self):
        try:
            duration = float(self.window_duration.text())
            if duration > 0:
                self.x_max = duration
                self.axes.set_xlim(0, self.x_max)
                for right_ax in self.right_axes_dict.values():
                    right_ax.set_xlim(0, self.x_max)
                if self._axis_lock:
                    self._axis_lock['xlim'] = (0.0, float(self.x_max))
                self._refresh_record_annotations()
                self.canvas.draw()
                self._update_zoom_status(0, self.x_max, is_duration_change=True)
        except (ValueError, TypeError):
            current_range = self.axes.get_xlim()
            self.window_duration.setText(f"{current_range[1]:.2f}")

    # ------------------------------------------------------------------
    # 鼠标拖拽缩放（横轴 / 纵轴 / 框选放大）与坐标轴临时锁定
    # ------------------------------------------------------------------
    def set_zoom_mode(self, mode):
        """切换鼠标拖拽缩放模式（x=横轴缩放 / y=纵轴缩放 / box=框选放大）"""
        if mode not in ('x', 'y', 'box'):
            return
        self._cancel_zoom_drag()
        self.zoom_mode = mode
        btn = self.zoom_mode_buttons.get(mode)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)

    def _zoom_target_axes(self, event):
        """缩放作用的坐标轴：主坐标轴或右侧实际值 Y 轴"""
        ax = getattr(event, 'inaxes', None)
        if ax is self.axes or ax in self.right_axes_dict.values():
            return ax
        return None

    def _start_zoom_drag(self, event):
        target_ax = self._zoom_target_axes(event)
        if target_ax is None or event.xdata is None or event.ydata is None:
            return
        self._cancel_zoom_drag()
        x0, y0 = float(event.xdata), float(event.ydata)
        xlim = tuple(float(v) for v in target_ax.get_xlim())
        ylim = tuple(float(v) for v in target_ax.get_ylim())
        mode = self.zoom_mode
        if mode == 'x':
            rect_xy, rect_w, rect_h = (x0, ylim[0]), 0.0, ylim[1] - ylim[0]
        elif mode == 'y':
            rect_xy, rect_w, rect_h = (xlim[0], y0), xlim[1] - xlim[0], 0.0
        else:
            rect_xy, rect_w, rect_h = (x0, y0), 0.0, 0.0
        self._zoom_rect = Rectangle(
            rect_xy, rect_w, rect_h, facecolor='#4a6cf7', edgecolor='#4a6cf7',
            alpha=0.15, linewidth=1.0, zorder=30)
        target_ax.add_patch(self._zoom_rect)
        self._zoom_drag = {
            'mode': mode, 'axes': target_ax,
            'x0': x0, 'y0': y0, 'x1': x0, 'y1': y0,
            'xlim0': xlim, 'ylim0': ylim,
        }
        self._hide_crosshair()
        self.canvas.draw_idle()

    def _update_zoom_drag(self, event):
        drag = self._zoom_drag
        if drag is None or self._zoom_rect is None:
            return
        if getattr(event, 'xdata', None) is not None:
            drag['x1'] = float(event.xdata)
        if getattr(event, 'ydata', None) is not None:
            drag['y1'] = float(event.ydata)
        x0, y0, x1, y1 = drag['x0'], drag['y0'], drag['x1'], drag['y1']
        xlim0, ylim0 = drag['xlim0'], drag['ylim0']
        mode = drag['mode']
        if mode == 'x':
            left, right = sorted((x0, x1))
            self._zoom_rect.set_xy((left, ylim0[0]))
            self._zoom_rect.set_width(right - left)
            self._zoom_rect.set_height(ylim0[1] - ylim0[0])
        elif mode == 'y':
            bottom, top = sorted((y0, y1))
            self._zoom_rect.set_xy((xlim0[0], bottom))
            self._zoom_rect.set_width(xlim0[1] - xlim0[0])
            self._zoom_rect.set_height(top - bottom)
        else:
            left, right = sorted((x0, x1))
            bottom, top = sorted((y0, y1))
            self._zoom_rect.set_xy((left, bottom))
            self._zoom_rect.set_width(right - left)
            self._zoom_rect.set_height(top - bottom)
        self.canvas.draw_idle()

    def _remove_zoom_rect(self):
        if self._zoom_rect is not None:
            try:
                self._zoom_rect.remove()
            except Exception as e:
                logger.debug("移除缩放预览框失败: %s", e)
            self._zoom_rect = None

    def _cancel_zoom_drag(self):
        self._remove_zoom_rect()
        self._zoom_drag = None

    def _apply_x_zoom(self, xmin, xmax):
        """将横轴范围应用到主坐标轴与所有右侧 Y 轴"""
        self.axes.set_xlim(xmin, xmax)
        for right_ax in self.right_axes_dict.values():
            right_ax.set_xlim(xmin, xmax)

    def _capture_axis_lock(self):
        """记录当前坐标轴范围作为临时锁定状态"""
        self._axis_lock = {
            'xlim': tuple(float(v) for v in self.axes.get_xlim()),
            'ylim': tuple(float(v) for v in self.axes.get_ylim()),
            'right_ylim': {name: tuple(float(v) for v in ax.get_ylim())
                           for name, ax in self.right_axes_dict.items()},
        }

    def _apply_axis_lock(self):
        lock = self._axis_lock
        if not lock:
            return
        self.axes.set_xlim(*lock['xlim'])
        self.axes.set_ylim(*lock['ylim'])
        for name, right_ax in self.right_axes_dict.items():
            right_ax.set_xlim(*lock['xlim'])
            ylim = lock.get('right_ylim', {}).get(name)
            if ylim is not None:
                right_ax.set_ylim(*ylim)

    def _finish_zoom_drag(self, event):
        drag = self._zoom_drag
        if drag is None:
            return
        if event is not None:
            if getattr(event, 'xdata', None) is not None:
                drag['x1'] = float(event.xdata)
            if getattr(event, 'ydata', None) is not None:
                drag['y1'] = float(event.ydata)
        mode = drag['mode']
        target_ax = drag['axes']
        x0, y0, x1, y1 = drag['x0'], drag['y0'], drag['x1'], drag['y1']
        self._remove_zoom_rect()
        self._zoom_drag = None
        if mode in ('x', 'box') and abs(x1 - x0) < 1e-12:
            return
        if mode in ('y', 'box') and abs(y1 - y0) < 1e-12:
            return
        if mode in ('x', 'box'):
            left, right = sorted((x0, x1))
            if right > left:
                self._apply_x_zoom(left, right)
        if mode in ('y', 'box'):
            bottom, top = sorted((y0, y1))
            if top > bottom:
                target_ax.set_ylim(bottom, top)
        self._capture_axis_lock()
        self._update_vertical_lines(draw=False, sync_record_lines=False, update_table=False)
        self._refresh_record_annotations()
        self.canvas.draw()
        self._update_zoom_status(*self.axes.get_xlim())

    def _on_span_select(self, xmin, xmax):
        """兼容旧接口：横轴范围缩放并锁定坐标轴"""
        if abs(xmax - xmin) < 1e-10:
            center = xmin
            span = max(0.1, center * 0.1)
            xmin, xmax = center - span / 2, center + span / 2
        self._apply_x_zoom(xmin, xmax)
        self._capture_axis_lock()
        self._update_vertical_lines(draw=False, sync_record_lines=False, update_table=False)
        self._refresh_record_annotations()
        self.canvas.draw()
        self._update_zoom_status(xmin, xmax)

    def _on_mouse_press(self, event):
        if getattr(event, 'button', 1) != 1:
            return
        if hasattr(event, 'dblclick') and event.dblclick:
            return
        if event.inaxes is None or event.xdata is None:
            return
        if event.inaxes == self.axes:
            if self.red_line and self._is_near_line(event.xdata, self.red_line_x):
                self.dragging = 'red'
                self.dragging_record = None
                self._cancel_zoom_drag()
                return
            if self.blue_line and self._is_near_line(event.xdata, self.blue_line_x):
                self.dragging = 'blue'
                self.dragging_record = None
                self._cancel_zoom_drag()
                return
            self.dragging = None
            # 检查数据录取线拖拽
            self.dragging_record = None
            for i, rec in enumerate(self.record_lines):
                if self._is_near_line(event.xdata, rec['x']):
                    self.dragging_record = i
                    self._cancel_zoom_drag()
                    return
        else:
            self.dragging = None
            self.dragging_record = None
        self._start_zoom_drag(event)

    def _on_mouse_motion(self, event):
        if self._zoom_drag is not None:
            self._update_zoom_drag(event)
            return
        if event.inaxes != self.axes or event.xdata is None or event.ydata is None:
            self._hide_crosshair()
            return
        if self.dragging:
            if self.dragging == 'red':
                self.red_line_x = event.xdata
            elif self.dragging == 'blue':
                self.blue_line_x = event.xdata
            # 拖拽期间只重画竖直线；参数表格统计合并到定时器中刷新，
            # 避免每个鼠标事件都对全部通道做一次全量扫描。
            self._update_vertical_lines(draw=True, sync_record_lines=False,
                                        update_table=False)
            self._drag_timer.start(Config.DRAG_UPDATE_INTERVAL_MS)
            self._hide_crosshair()
            return

        # 拖拽数据录取线模式
        if self.dragging_record is not None:
            if 0 <= self.dragging_record < len(self.record_lines):
                self.record_lines[self.dragging_record]['x'] = event.xdata
                # 只更新线的位置，数值标注等定时器到期后一次性计算
                self._update_record_lines(with_values=False)
                self.canvas.draw_idle()
                self._drag_timer.start(Config.DRAG_UPDATE_INTERVAL_MS)
            self._hide_crosshair()
            return

        self._update_crosshair(event.xdata, event.ydata)

    def _update_crosshair(self, x, y):
        if self.crosshair_v is None:
            self.crosshair_v = self.axes.axvline(x=x, color='gray', linewidth=0.5, linestyle='--', alpha=0.6, zorder=20)
        else:
            self.crosshair_v.set_xdata([x, x])
            self.crosshair_v.set_visible(True)
        if self.crosshair_h is None:
            self.crosshair_h = self.axes.axhline(y=y, color='gray', linewidth=0.5, linestyle='--', alpha=0.6, zorder=20)
        else:
            self.crosshair_h.set_ydata([y, y])
            self.crosshair_h.set_visible(True)
        label = f"X={x:.4f}s  Y={y:.4f}"
        if self.crosshair_text is None:
            self.crosshair_text = self.axes.text(
                0.02, 0.98, label, transform=self.axes.transAxes,
                fontsize=8, ha='left', va='top',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='lightyellow', alpha=0.85),
                zorder=25)
        else:
            self.crosshair_text.set_text(label)
            self.crosshair_text.set_visible(True)
        self.canvas.draw_idle()

    def _hide_crosshair(self):
        for obj in [self.crosshair_v, self.crosshair_h, self.crosshair_text]:
            if obj:
                obj.set_visible(False)
        if any([self.crosshair_v, self.crosshair_h, self.crosshair_text]):
            self.canvas.draw_idle()

    def _on_mouse_release(self, event):
        if self._zoom_drag is not None:
            self._finish_zoom_drag(event)
            return
        if self.dragging:
            self.dragging = None
            self._drag_timer.stop()
            # 松手时补一次完整刷新（含参数表格统计）
            self._update_vertical_lines(draw=True, sync_record_lines=False, update_table=True)
        if self.dragging_record is not None:
            self.dragging_record = None
            self._drag_timer.stop()
            self._update_record_lines(with_values=True)
            self.canvas.draw_idle()

    def _on_navigation(self, event):
        if (hasattr(event, 'dblclick') and event.dblclick
                and self._zoom_target_axes(event) is not None):
            self._reset_zoom()

    def _on_scroll(self, event):
        if event.inaxes is None:
            return
        target_ax = event.inaxes
        y_min, y_max = target_ax.get_ylim()
        y_range = y_max - y_min
        if abs(y_range) < 1e-15:
            return
        scale_factor = 0.8 if event.button == 'up' else 1.25
        y_center = event.ydata if event.ydata is not None else (y_min + y_max) / 2
        ratio = (y_center - y_min) / y_range
        new_range = y_range * scale_factor
        new_y_min = y_center - new_range * ratio
        new_y_max = y_center + new_range * (1 - ratio)
        target_ax.set_ylim(new_y_min, new_y_max)
        if self._axis_lock is not None:
            self._capture_axis_lock()
        self._refresh_record_annotations()
        self.canvas.draw_idle()
        main_frame = self.window()
        if hasattr(main_frame, 'status_bar'):
            zoom_action = "放大" if event.button == 'up' else "缩小"
            axis_name = "主Y轴" if target_ax is self.axes else "右侧Y轴"
            status_text = f"Y轴{zoom_action} | {axis_name}范围: {new_y_min:.4f} ~ {new_y_max:.4f}"
            main_frame.status_bar.showMessage(status_text)

    def _on_red_line_toggle(self, state):
        if self.red_line_check.isChecked() and self.red_line_x is None:
            x_range = self.axes.get_xlim()
            self.red_line_x = x_range[0] + (x_range[1] - x_range[0]) * 0.3
        self._update_vertical_lines()

    def _on_blue_line_toggle(self, state):
        if self.blue_line_check.isChecked() and self.blue_line_x is None:
            x_range = self.axes.get_xlim()
            self.blue_line_x = x_range[0] + (x_range[1] - x_range[0]) * 0.7
        self._update_vertical_lines()

    def _update_vertical_lines(self, draw=True, sync_record_lines=True, update_table=True):
        """刷新红/蓝竖直线、阴影与时刻标注。

        draw                是否立即重绘（批量绘制时由调用方统一 draw，避免重复渲染）
        sync_record_lines   是否同步重算录取线标注（拖拽过程中无需重算）
        update_table        是否刷新参数表格统计（拖拽期间由节流定时器合并刷新）
        """
        for obj in [self.red_line, self.blue_line,
                    getattr(self, 'red_time_text', None),
                    getattr(self, 'blue_time_text', None),
                    self.red_shadow, self.blue_shadow]:
            if obj and hasattr(obj, 'remove'):
                try:
                    obj.remove()
                except Exception as e:
                    logger.debug("移除竖直线 artist 失败: %s", e)
        self.red_line = self.blue_line = None
        self.red_time_text = self.blue_time_text = None
        self.red_shadow = self.blue_shadow = None

        ylim = self.axes.get_ylim()
        xlim = self.axes.get_xlim()
        y_top = ylim[1] - (ylim[1] - ylim[0]) * 0.05

        main_frame = self.window()
        show_shadow = getattr(main_frame.data_manager, 'show_effective_shadow', False)
        window_size = getattr(main_frame.data_manager, 'effective_value_window', 0.0)

        if self.red_line_check.isChecked() and self.red_line_x is not None:
            if show_shadow and window_size > 0:
                self.red_shadow = self.axes.axvspan(
                    self.red_line_x - window_size, self.red_line_x + window_size,
                    alpha=0.12, color='red', zorder=5)
            self.red_line = self.axes.axvline(x=self.red_line_x, color='red',
                                              linewidth=1, linestyle='-', zorder=10, alpha=0.8)
            self.red_time_text = self.axes.text(
                self.red_line_x + (xlim[1]-xlim[0])*0.005, y_top,
                f"{self.red_line_x:.3f}s", color='red', fontsize=8,
                ha='left', va='bottom', fontweight='bold', zorder=11)

        if self.blue_line_check.isChecked() and self.blue_line_x is not None:
            if show_shadow and window_size > 0:
                self.blue_shadow = self.axes.axvspan(
                    self.blue_line_x - window_size, self.blue_line_x + window_size,
                    alpha=0.12, color='blue', zorder=5)
            self.blue_line = self.axes.axvline(x=self.blue_line_x, color='blue',
                                               linewidth=1, linestyle='-', zorder=10, alpha=0.8)
            self.blue_time_text = self.axes.text(
                self.blue_line_x + (xlim[1]-xlim[0])*0.005, y_top,
                f"{self.blue_line_x:.3f}s", color='blue', fontsize=8,
                ha='left', va='bottom', fontweight='bold', zorder=11)

        if update_table:
            self.on_vertical_lines_changed(self.red_line_x, self.blue_line_x)
        # 同步刷新数据录取线位置（随坐标范围变化重新定位标注）
        if sync_record_lines:
            self._update_record_lines()
        if draw:
            self.canvas.draw()

    # ------------------------------------------------------------------
    # 数据录取竖直线（紫色）
    # ------------------------------------------------------------------
    def _refresh_record_annotations(self):
        """坐标范围变化后重新定位录取线标注（缩放/复原/框选）"""
        if self.record_lines:
            self._update_record_lines(with_values=True)

    def _flush_drag_update(self):
        """拖拽/连续交互的合并刷新：定时器到期或鼠标释放时执行一次完整更新"""
        if self.dragging:
            self._update_vertical_lines(draw=True, sync_record_lines=False, update_table=True)
        elif self.dragging_record is not None:
            self._update_record_lines(with_values=True)
            self.canvas.draw_idle()

    def _on_add_record_line(self):
        """添加数据录取竖直线"""
        if not self.current_plots:
            QMessageBox.information(self, "提示", "请先绘制参数曲线后再添加数据录取线")
            return
        xlim = self.axes.get_xlim()
        x = xlim[0] + (xlim[1] - xlim[0]) * 0.5
        self.record_lines.append({'x': x})
        self._update_record_lines()
        self.canvas.draw()

    def _on_delete_record_line(self):
        """删除最近添加的数据录取竖直线（工具栏「删除录取线」入口）"""
        if not self.record_lines:
            QMessageBox.information(self, "提示", "当前没有可删除的数据录取线")
            return False
        return self.remove_record_line(-1)

    def remove_record_line(self, index=-1):
        """按索引删除一条数据录取线并刷新标注；删除成功返回 True"""
        if not self.record_lines:
            return False
        try:
            self.record_lines.pop(index)
        except (IndexError, TypeError):
            return False
        self._update_record_lines()
        self.canvas.draw()
        return True

    def _update_record_lines(self, with_values=True):
        """绘制/刷新所有数据录取竖直线及其有效值标注

        with_values=False 时只画线与时刻文本，跳过逐通道的有效值计算
        （拖拽过程中使用，避免每个鼠标事件都做全量扫描）。
        """
        for artist in self.record_artists:
            try:
                artist.remove()
            except Exception as e:
                logger.debug("移除录取线 artist 失败: %s", e)
        self.record_artists = []

        if not self.record_lines:
            return

        ylim = self.axes.get_ylim()
        xlim = self.axes.get_xlim()
        x_span = xlim[1] - xlim[0]
        y_range = ylim[1] - ylim[0]
        y_bottom = ylim[0] + y_range * 0.02  # 横轴以下显示时刻

        main_frame = self.window()
        window_size = getattr(getattr(main_frame, 'data_manager', None),
                              'effective_value_window', 0.0)
        dx = x_span * 0.005

        for i, rec in enumerate(self.record_lines, 1):
            x = rec['x']
            line = self.axes.axvline(x=x, color='purple', linewidth=1,
                                     linestyle='-', zorder=10, alpha=0.8)
            self.record_artists.append(line)
            time_text = self.axes.text(
                x + dx, y_bottom, f"{x:.3f}s",
                color='purple', fontsize=8, ha='left', va='top',
                fontweight='bold', zorder=11)
            self.record_artists.append(time_text)

            # 每条参数曲线在该时刻的有效值标注（交点右上方，颜色与曲线一致）
            # 拖拽过程中先跳过，由 _flush_drag_update 合并计算
            if not with_values:
                continue
            for name, plot_line in self.current_plots.items():
                data = self.original_data.get(name)
                if data is None or len(data['x']) == 0:
                    continue
                xd, yd = data['x'], data['y']
                idx = self._nearest_index(xd, x)
                if idx < 0:
                    continue
                y_raw = float(yd[idx])
                # 归一化通道的曲线按各自量程缩放到 0~100，标注必须使用同一
                # 归一化坐标，否则会偏离曲线甚至超出坐标轴被裁剪而“看不见”；
                # 显示实际值的通道走右侧独立坐标轴，用原始值即可。
                if name in self.right_axes_dict:
                    y_pos = y_raw
                else:
                    ymn, ymx = float(np.nanmin(yd)), float(np.nanmax(yd))
                    if np.isfinite(ymn) and np.isfinite(ymx) and ymx != ymn:
                        y_pos = (y_raw - ymn) / (ymx - ymn) * 100.0
                    else:
                        y_pos = 100.0
                # 界面标注只显示两位小数（CSV 导出仍保留 6 位精度）
                eff = self._calc_effective_value(name, x, window_size, decimals=2)
                if eff is None:
                    continue
                txt = plot_line.axes.text(
                    x + dx, y_pos, eff,
                    color=plot_line.get_color(), fontsize=7,
                    ha='left', va='bottom', zorder=12)
                self.record_artists.append(txt)

    def _calc_effective_value(self, channel_name, line_x, window_size=None, decimals=6):
        """计算录取线/竖直线时刻的有效值（委托后端 analysis.calc_effective_value）"""
        if window_size is None:
            try:
                main_frame = self.window()
                window_size = getattr(getattr(main_frame, 'data_manager', None),
                                      'effective_value_window', 10.0)
            except Exception:
                window_size = 10.0
        return AnalysisService.calc_effective_value(
            self.original_data, channel_name, line_x, window_size, decimals=decimals)


    def _is_near_line(self, x, line_x, threshold=0.01):
        if line_x is None:
            return False
        x_range = self.axes.get_xlim()
        return abs(x - line_x) < (x_range[1] - x_range[0]) * threshold

    def _reset_zoom(self):
        """双击绘图区：取消坐标轴缩放并解除临时锁定"""
        self._axis_lock = None
        self._cancel_zoom_drag()
        if not self.original_data:
            x_min, x_max = 0, Config.DEFAULT_WINDOW_DURATION
            self.axes.set_xlim(x_min, x_max)
            for right_ax in self.right_axes_dict.values():
                right_ax.set_xlim(x_min, x_max)
            self.canvas.draw()
            return
        try:
            max_time = 0
            for channel_data in self.original_data.values():
                if len(channel_data['x']) > 0:
                    channel_max = np.max(channel_data['x'])
                    max_time = max(max_time, channel_max)
            self.x_max = max_time
            self.window_duration.setText(f"{self.x_max:.2f}")
            self.axes.set_xlim(0, self.x_max)
            for right_ax in self.right_axes_dict.values():
                right_ax.set_xlim(0, self.x_max)
            self._auto_scale_y()
            self._update_vertical_lines(draw=False, sync_record_lines=False, update_table=False)
            self._refresh_record_annotations()
            self.canvas.draw()
            self._update_zoom_status(0, self.x_max, is_reset=True)
        except Exception:
            self.x_max = Config.DEFAULT_WINDOW_DURATION
            self.axes.set_xlim(0, self.x_max)
            for right_ax in self.right_axes_dict.values():
                right_ax.set_xlim(0, self.x_max)
            self.canvas.draw()

    def _auto_scale_y(self):
        if not self.current_plots:
            return
        y_min, y_max = float('inf'), float('-inf')
        for name, line in self.current_plots.items():
            if name in self.right_axes_dict:
                continue
            # 优先使用全量口径的数值范围（_plot_y_limits 在 _create_plot_info 中记录），
            # 避免降采样丢掉尖峰导致左右轴缩放范围不一致
            limits = self._plot_y_limits.get(name)
            if limits is None:
                ydata = line.get_ydata()
                if len(ydata) == 0:
                    continue
                limits = (float(np.nanmin(ydata)), float(np.nanmax(ydata)))
            if np.isfinite(limits[0]) and np.isfinite(limits[1]):
                y_min = min(y_min, limits[0])
                y_max = max(y_max, limits[1])
        if y_min != float('inf'):
            if abs(y_max - y_min) < 1e-10:
                y_min, y_max = y_min - 0.1, y_max + 0.1
            else:
                margin = (y_max - y_min) * 0.05
                y_min, y_max = y_min - margin, y_max + margin
            self.axes.set_ylim(y_min, y_max)
        for channel_name, right_ax in self.right_axes_dict.items():
            if channel_name in self.original_data:
                y_data = self.original_data[channel_name]['y']
                if len(y_data) == 0:
                    continue
                finite = np.isfinite(y_data)
                if not np.any(finite):
                    continue
                y_min, y_max = float(np.min(y_data[finite])), float(np.max(y_data[finite]))
                if abs(y_max - y_min) < 1e-10:
                    y_min, y_max = y_min - 0.1, y_max + 0.1
                else:
                    margin = (y_max - y_min) * 0.05
                    y_min, y_max = y_min - margin, y_max + margin
                right_ax.set_ylim(y_min, y_max)

    def _update_zoom_status(self, xmin, xmax, is_reset=False, is_duration_change=False):
        try:
            main_frame = self.window()
            if not hasattr(main_frame, 'status_bar'):
                return
            duration = xmax - xmin
            if is_reset:
                status_text = f"缩放已复原 | 数据范围: {xmin:.2f}s - {xmax:.2f}s | 时长: {duration:.2f}s"
            elif is_duration_change:
                status_text = f"窗口时长已设置 | 范围: {xmin:.2f}s - {xmax:.2f}s | 时长: {duration:.2f}s"
            else:
                data_duration = self.x_max
                zoom_ratio = data_duration / duration if duration > 0 else 1.0
                visible_points = 0
                if hasattr(self, 'original_data') and self.original_data:
                    for channel_data in self.original_data.values():
                        x_data = channel_data['x']
                        visible_points = max(visible_points, np.sum((x_data >= xmin) & (x_data <= xmax)))
                if visible_points > 0:
                    status_text = f"已缩放 | 范围: {xmin:.2f}s - {xmax:.2f}s | 时长: {duration:.2f}s | 缩放: {zoom_ratio:.1f}x | 数据点: {visible_points}"
                else:
                    status_text = f"已缩放 | 范围: {xmin:.2f}s - {xmax:.2f}s | 时长: {duration:.2f}s | 缩放: {zoom_ratio:.1f}x"
            main_frame.status_bar.showMessage(status_text)
        except Exception:
            pass

    def _show_export_success(self, title, text, file_path):
        """导出/保存成功的提示对话框，附带「打开文件」按钮便于立即查看结果"""
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        open_btn = box.addButton("打开文件", QMessageBox.ActionRole)
        box.addButton("关闭", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is open_btn:
            self._open_file_with_default_app(file_path)

    def _open_file_with_default_app(self, file_path):
        """用系统默认程序打开文件（CSV → 表格软件，图像 → 看图软件等）"""
        try:
            opened = QDesktopServices.openUrl(QUrl.fromLocalFile(osp.abspath(file_path)))
            if not opened:
                raise RuntimeError("系统拒绝打开该文件")
        except Exception as e:
            logger.warning("打开导出文件失败 %s: %s", file_path, e)
            QMessageBox.critical(self, "错误",
                                 f"无法打开文件:\n{file_path}\n\n{type(e).__name__}: {e}")

    def on_export_data(self):
        if not self.original_data:
            QMessageBox.information(self, "提示", "没有数据可导出")
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "导出数据", "", "CSV files (*.csv);;All files (*.*)")
        if file_path:
            try:
                self._export_data_advanced(file_path)
                self._show_export_success("成功", f"数据已导出到:\n{file_path}", file_path)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出数据失败: {str(e)}")

    def on_export_effective_values(self):
        if not self.current_plots:
            QMessageBox.information(self, "提示", "没有数据可导出")
            return
        has_red_line = self.red_line_x is not None
        has_blue_line = self.blue_line_x is not None
        has_records = bool(self.record_lines)
        if not has_red_line and not has_blue_line and not has_records:
            QMessageBox.information(self, "提示", "请先添加红色/蓝色竖直线或数据录取线")
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "导出有效值", "", "CSV files (*.csv);;All files (*.*)")
        if file_path:
            try:
                self._export_effective_values_csv(file_path, has_red_line, has_blue_line)
                self._show_export_success("成功", f"有效值已导出到:\n{file_path}", file_path)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出有效值失败: {str(e)}")

    def on_save_image(self):
        if not self.current_plots:
            QMessageBox.information(self, "提示", "没有图像可保存")
            return
        old_xlabel = self.axes.xaxis.label.get_fontsize()
        old_ylabel = self.axes.yaxis.label.get_fontsize()
        old_tick_label = self.axes.xaxis.get_ticklabels()
        old_tick_size = old_tick_label[0].get_fontsize() if old_tick_label else 9
        legend = self.axes.get_legend()
        old_legend_size = legend.get_texts()[0].get_fontsize() if legend and legend.get_texts() else 8
        crosshair_state = []
        for obj in [self.crosshair_v, self.crosshair_h, self.crosshair_text]:
            if obj is not None:
                crosshair_state.append((obj, obj.get_visible()))
                obj.set_visible(False)

        dlg = SaveImageDialog(self, self)
        result = dlg.exec_()
        settings = dlg.get_settings() if result == QDialog.Accepted else None

        if result != QDialog.Accepted:
            self.axes.xaxis.label.set_fontsize(old_xlabel)
            self.axes.yaxis.label.set_fontsize(old_ylabel)
            self.axes.tick_params(axis='both', labelsize=old_tick_size)
            for right_ax in self.right_axes_dict.values():
                right_ax.yaxis.label.set_fontsize(old_ylabel)
                right_ax.tick_params(axis='y', labelsize=old_tick_size)
            if legend:
                for text in legend.get_texts():
                    text.set_fontsize(old_legend_size)
            for obj, was_visible in crosshair_state:
                obj.set_visible(was_visible)
            self.figure.tight_layout(pad=1.0)
            self.canvas.draw()
            return

        axis_font = settings['axis_font_size']
        legend_font = settings['legend_font_size']
        self.axes.xaxis.label.set_fontsize(axis_font)
        self.axes.yaxis.label.set_fontsize(axis_font)
        self.axes.tick_params(axis='both', labelsize=axis_font)
        for right_ax in self.right_axes_dict.values():
            right_ax.yaxis.label.set_fontsize(axis_font)
            right_ax.tick_params(axis='y', labelsize=axis_font)
        if legend:
            for text in legend.get_texts():
                text.set_fontsize(legend_font)
        self.figure.tight_layout(pad=1.0)
        self.canvas.draw()

        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存图像", "",
            "PNG files (*.png);;JPEG files (*.jpg);;PDF files (*.pdf);;All files (*.*)")
        if file_path:
            try:
                self._export_service.export_figure(self.figure, file_path, dpi=300)
                self._show_export_success("成功", f"图像已保存到:\n{file_path}", file_path)
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存图像失败: {str(e)}")

        self.axes.xaxis.label.set_fontsize(old_xlabel)
        self.axes.yaxis.label.set_fontsize(old_ylabel)
        self.axes.tick_params(axis='both', labelsize=old_tick_size)
        for right_ax in self.right_axes_dict.values():
            right_ax.yaxis.label.set_fontsize(old_ylabel)
            right_ax.tick_params(axis='y', labelsize=old_tick_size)
        if legend:
            for text in legend.get_texts():
                text.set_fontsize(old_legend_size)
        for obj, was_visible in crosshair_state:
            obj.set_visible(was_visible)
        self.figure.tight_layout(pad=1.0)
        self.canvas.draw()

    def _export_data_advanced(self, file_path):
        """导出原始数据 CSV（参数采样间隔取自参数表格，格式规则在后端 export）"""
        if not self.original_data:
            return
        main_frame = self.window()
        param_panel = main_frame.param_panel
        sample_time_map = {}
        for i in range(param_panel.grid.rowCount()):
            name_item = param_panel.grid.item(i, 0)
            if name_item and name_item.text():
                try:
                    sample_time_map[name_item.text()] = float(
                        param_panel.grid.item(i, 1).text())
                except (ValueError, AttributeError):
                    sample_time_map[name_item.text()] = Config.DEFAULT_SAMPLE_TIME
        self._export_service.export_channel_data_csv(
            file_path, self.original_data, sample_time_map)

    def _param_rows_for_export(self):
        """收集参数表格行数据供后端有效值导出使用"""
        main_frame = self.window()
        param_panel = main_frame.param_panel
        rows = []
        for i in range(param_panel.grid.rowCount()):
            display_item = param_panel.grid.item(i, 0)
            if not display_item or not display_item.text():
                continue
            legend_item = param_panel.grid.item(i, 7)
            rows.append({
                'display_name': display_item.text(),
                'legend_name': legend_item.text() if legend_item else '',
                'red_value': param_panel.grid.item(i, 13).text() if param_panel.grid.item(i, 13) else "",
                'red_effective': param_panel.grid.item(i, 15).text() if param_panel.grid.item(i, 15) else "",
                'blue_value': param_panel.grid.item(i, 14).text() if param_panel.grid.item(i, 14) else "",
                'blue_effective': param_panel.grid.item(i, 16).text() if param_panel.grid.item(i, 16) else "",
            })
        return rows

    def _export_effective_values_csv(self, file_path, has_red_line, has_blue_line):
        main_frame = self.window()
        window = getattr(getattr(main_frame, 'data_manager', None),
                         'effective_value_window', 10.0)
        self._export_service.export_effective_values_csv(
            file_path, self._param_rows_for_export(), self.original_data,
            red_line_x=self.red_line_x, blue_line_x=self.blue_line_x,
            record_lines=self.record_lines,
            effective_value_window=window,
            include_red=has_red_line, include_blue=has_blue_line)



    def clear_plot(self, reset_zoom=False):
        """清空绘图内容。

        reset_zoom=False（默认）时保留临时锁定的坐标轴范围（用于增删参数导致
        无曲线可画的场景）；打开新文件/重新加载时传 True 解除缩放锁定。
        """
        self._cancel_zoom_drag()
        if reset_zoom:
            self._axis_lock = None
        self._clear_plot()
        self.axes.set_xlabel('时间 (s)', fontsize=9)
        self.axes.set_ylabel('数值', fontsize=9)
        self.axes.grid(True, alpha=0.3)
        if self._axis_lock:
            self._apply_axis_lock()
        else:
            self.axes.set_xlim(0, self.x_max)
        self.figure.tight_layout()
        self.canvas.draw()
        self.red_line_x = self.blue_line_x = None
        self.red_line_check.setChecked(False)
        self.blue_line_check.setChecked(False)
        self._update_vertical_lines()


# 兼容旧类名
MatplotlibPlotPanel = PlotView
