# -*- coding: utf-8 -*-
"""性能数据自动录取领域包（纯业务规则，不依赖 PySide2/Qt 与具体文件 I/O）。

模块划分：
- ``constants``     常量与阈值
- ``naming``        名称归一化/模式标题解析/数值格式化
- ``timeline``      时间轴、穿越时刻、采样间隔估算
- ``models``        要求值/记录表/匹配结果/载荷时段/时序信号/结果模型
- ``selection``     工作模式/记录表选择
- ``matching``      记录行参数 → TDMS 通道启发式匹配
- ``load_window``   载荷满足时段求解
- ``time_analysis`` 起动/自加速/余转时刻解析
- ``calculation``   试验值计算与曲线收集
"""
from app.domain.auto_record.constants import (
    MIN_INTERVAL_MS, EXCLUDED_MARKERS, LOAD_PARAM_QUANTITIES, TIME_QUANTITIES,
    RPM_THRESHOLD_START, RPM_THRESHOLD_ACCEL, RPM_THRESHOLD_COAST_HIGH,
    RPM_THRESHOLD_ZERO, MODE_KEYWORDS,
)
from app.domain.auto_record.naming import (
    normalize_param, format_value, extract_mode_from_title,
)
from app.domain.auto_record.timeline import (
    total_seconds, time_axis, crossing_time, first_rising_edge,
    interp_clean, estimate_intervals,
)
from app.domain.auto_record.models import (
    Requirement, RecordRow, RecordTable, DEFAULT_COLS,
    ChannelInfo, ChannelMatch, LoadWindowResult, TimeSignals,
    AutoRecordOutcome,
)
from app.domain.auto_record.selection import select_mode_table
from app.domain.auto_record.matching import CHANNEL_HINTS, match_channel
from app.domain.auto_record.load_window import find_load_window
from app.domain.auto_record.time_analysis import resolve_time_signals
from app.domain.auto_record.calculation import compute_values

__all__ = [
    'MIN_INTERVAL_MS', 'EXCLUDED_MARKERS', 'LOAD_PARAM_QUANTITIES',
    'TIME_QUANTITIES', 'RPM_THRESHOLD_START', 'RPM_THRESHOLD_ACCEL',
    'RPM_THRESHOLD_COAST_HIGH', 'RPM_THRESHOLD_ZERO', 'MODE_KEYWORDS',
    'normalize_param', 'format_value', 'extract_mode_from_title',
    'total_seconds', 'time_axis', 'crossing_time', 'first_rising_edge',
    'interp_clean', 'estimate_intervals', 'Requirement', 'RecordRow',
    'RecordTable', 'DEFAULT_COLS', 'ChannelInfo', 'ChannelMatch',
    'LoadWindowResult', 'TimeSignals', 'AutoRecordOutcome',
    'select_mode_table', 'CHANNEL_HINTS', 'match_channel',
    'find_load_window', 'resolve_time_signals', 'compute_values',
]
