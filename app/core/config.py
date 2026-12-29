# -*- coding: utf-8 -*-
"""全局配置常量。"""
from collections import OrderedDict


class Config:
    """配置常量类（界面/算法相关的可调参数集中在此，避免在代码里散落魔法值）"""
    DEFAULT_SAMPLE_TIME = 20.0
    DEFAULT_WINDOW_DURATION = 10.0
    DEFAULT_LINEWIDTH = 0.5

    # 绘图：超过该点数才做 LTTB 降采样，输出点数即该阈值
    DOWNSAMPLE_THRESHOLD = 4000
    # 通道数据缓存条目上限（LRU），防止长时间浏览大文件后内存无限膨胀
    CACHE_MAX_ITEMS = 256
    # 拖拽/滚轮等高频交互的合并刷新间隔（毫秒）
    DRAG_UPDATE_INTERVAL_MS = 80
    # 参数表格改动后的防抖重绘间隔（毫秒）
    REDRAW_DEBOUNCE_MS = 150
    # 通道搜索输入的防抖间隔（毫秒）
    SEARCH_DEBOUNCE_MS = 250
    # 判定“点中竖直线”的容差（占 X 轴范围的比例）
    NEAR_LINE_TOLERANCE = 0.01
    # 最近采样点与目标时刻的最大允许偏差（秒），超出则不显示瞬时值
    NEAREST_POINT_TOLERANCE = 0.1
    # 有效值窗口内无数据时使用的默认窗口（秒）
    DEFAULT_EFFECTIVE_WINDOW = 10.0
    # 坐标轴/图例/标注字号
    FONT_AXIS_LABEL = 9
    FONT_LEGEND = 8
    FONT_ANNOTATION = 8
    # 关键字过滤：DataManager 属性名 → 命中即排除的关键字
    KEYWORD_FILTERS = OrderedDict([
        ('skip_fault_params', '故障'),
        ('skip_reserve_params', '保留'),
        ('skip_predefined_params', '预留'),
        ('skip_standby_params', '备用'),
        ('skip_idle_params', '空闲'),
        ('skip_delete_params', '删除'),
    ])
    # 支持的 Excel 扩展名
    EXCEL_EXTENSIONS = ('.xls', '.xlsx')

    EFFECTIVE_VALUE_METHODS = OrderedDict([
        ("瞬时值", 0.0),
        ("前后1秒平均值", 1.0),
        ("前后3秒平均值", 3.0),
        ("前后5秒平均值", 5.0),
        ("前后10秒平均值", 10.0),
    ])
    COLOR_PALETTE = [
        "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
        "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
        "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5",
        "#c49c94", "#f7b6d2", "#c7c7c7",
    ]
    LINESTYLE_MAP = {'实线': '-', '虚线': '--', '点线': ':', '点划线': '-.'}
    LINESTYLE_CHOICES = list(LINESTYLE_MAP.keys())
    LINEWIDTH_CHOICES = ['0.5', '1.0', '1.5', '2.0', '2.5', '3.0']
