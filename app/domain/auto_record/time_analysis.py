# -*- coding: utf-8 -*-
"""转速/起动命令时序特征解析（起动、自加速、余转时刻）。"""
import numpy as np

from app.domain.auto_record.constants import (
    RPM_THRESHOLD_START, RPM_THRESHOLD_ACCEL,
    RPM_THRESHOLD_COAST_HIGH, RPM_THRESHOLD_ZERO,
)
from app.domain.auto_record.models import ChannelMatch, TimeSignals
from app.domain.auto_record.timeline import (
    total_seconds, time_axis, crossing_time, first_rising_edge,
)


def _find_start_command_channel(src):
    """在数据源中查找“起动命令 / 起动中”类信号通道"""
    if src is None or not src.ok:
        return None
    for kw in ('APU起动中', '起动中', '起动燃油控制阀控制信号', '[APSC]RIU4C-IPU起动', 'IPU起动'):
        for ci in src.channels:
            if kw in ci.name and not any(x in ci.name for x in ('故障', '停车', '排泄', '转速')):
                return ci
    return None


def resolve_time_signals(table, sources, intervals, matches):
    """解析转速与起动命令通道，求起动 / 自加速 / 余转时刻。"""
    ts = TimeSignals()
    speed_match = None
    for row in table.rows:
        if row.quantity == '转速' and not row.skip:
            m = matches.get(row.row_idx)
            if m is not None and m.source_label in sources and sources[m.source_label].ok:
                speed_match = m
                break
    if speed_match is None:
        for label in ('控制器', '台架'):
            src = sources.get(label)
            if src is None or not src.ok:
                continue
            for ci in src.channels:
                if ci.name in ('APU转速(%)', '[APSC]APU转子转速1', '[LAN]IPU转速1', 'APU转速'):
                    speed_match = ChannelMatch(label, ci, 0.0)
                    break
            if speed_match is not None:
                break
    if speed_match is None:
        ts.warnings.append('未找到转速通道，无法计算时间类参数')
        return ts
    try:
        src = sources[speed_match.source_label]
        tot = total_seconds(src.primary_length(), intervals[speed_match.source_label])
        sp = src.get(speed_match.channel)
        t = time_axis(speed_match.channel.length, tot)
    except Exception as e:
        ts.warnings.append('读取转速数据失败: %s' % e)
        return ts
    ts.speed_source = speed_match.source_label
    ts.speed_channel = speed_match.channel
    ts.speed_values = sp
    ts.speed_time = t

    # 起动命令通道：优先在转速同一数据源内查找
    cmd = _find_start_command_channel(src)
    cmd_src = src
    cmd_label = speed_match.source_label
    if cmd is None:
        other_label = '控制器' if speed_match.source_label == '台架' else '台架'
        other = sources.get(other_label)
        if other is not None and other.ok:
            cmd = _find_start_command_channel(other)
            if cmd is not None:
                cmd_src = other
                cmd_label = other_label
    t_cmd = None
    if cmd is not None:
        try:
            ctot = total_seconds(cmd_src.primary_length(), intervals[cmd_label])
            ct = time_axis(cmd.length, ctot)
            cdata = cmd_src.get(cmd)
            t_cmd = first_rising_edge(ct, cdata)
            ts.cmd_channel = cmd
            ts.cmd_source = cmd_label
        except Exception as e:
            ts.warnings.append('读取起动命令通道失败: %s' % e)
            t_cmd = None
    if t_cmd is None:
        t_cmd = crossing_time(t, sp, 2.0, rising=True, after=0.0)
        ts.warnings.append('未找到起动命令信号，起动时刻改用转速首次超过 2% 的时刻')
    ts.t_cmd = t_cmd
    if t_cmd is not None:
        ts.t_55 = crossing_time(t, sp, RPM_THRESHOLD_ACCEL, rising=True, after=t_cmd)
        ts.t_98 = crossing_time(t, sp, RPM_THRESHOLD_START, rising=True, after=t_cmd)
        if ts.t_98 is None:
            ts.warnings.append('转速未达到 98%，起动时间无法计算')
    # 余转时间：高转速平台结束（最后一次≥99%）→ 转速降为 0
    finite = np.isfinite(sp)
    high_idx = np.flatnonzero(finite & (sp >= RPM_THRESHOLD_COAST_HIGH))
    if high_idx.size:
        i_last = int(high_idx[-1])
        ts.t_coast = float(t[i_last])
        t_zero = crossing_time(t, sp, RPM_THRESHOLD_ZERO, rising=False, after=ts.t_coast)
        if t_zero is None:
            t_zero = crossing_time(t, sp, 1.0, rising=False, after=ts.t_coast)
        ts.t_zero = t_zero
        if ts.t_zero is None:
            ts.warnings.append('停车后转速未降到 0，余转时间无法计算')
    else:
        ts.warnings.append('未检测到 100% 转速平台，余转时间无法计算')
    return ts
