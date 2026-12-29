# -*- coding: utf-8 -*-
"""按记录行要求计算试验值并收集绘图曲线。"""
import numpy as np

from app.domain.auto_record.naming import format_value
from app.domain.auto_record.timeline import total_seconds, time_axis


def _row_window(row, load_res, tsig):
    """返回记录行对应的计算时间窗口 (t0, t1)；None 表示无法确定"""
    sec = row.section or ''
    if '起动阶段' in sec:
        if tsig is not None and tsig.t_cmd is not None and tsig.t_98 is not None:
            return (float(tsig.t_cmd), float(tsig.t_98))
        return None
    if '阶段' in sec:
        if load_res is not None and load_res.ok:
            return (float(load_res.t0), float(load_res.t1))
        return None
    return (0.0, float('inf'))


def compute_values(table, sources, intervals, matches, load_res, tsig, curves=None):
    """计算各行“试验值”，返回 {row_idx: 'text'}；同时收集绘图曲线到 curves"""
    values = {}
    if curves is None:
        curves = []
    seen_curves = set()

    def _add_curve(label, unit, t, y):
        key = (label, unit)
        if key in seen_curves:
            return
        seen_curves.add(key)
        curves.append({'name': label, 'unit': unit, 't': t, 'y': y})

    totals = {}
    for label, src in sources.items():
        if src is not None and src.ok and label in intervals:
            totals[label] = total_seconds(src.primary_length(), intervals[label])

    # 预先找“起动电流最大时”所需的电流行匹配
    current_match = None
    for row in table.rows:
        if row.skip:
            continue
        if row.quantity == '起动电流':
            m = matches.get(row.row_idx)
            if m is not None:
                current_match = m
                break

    for row in table.rows:
        if row.skip:
            continue
        if row.is_time_quantity:
            val = None
            if row.quantity == '起动时间':
                if tsig and tsig.t_cmd is not None and tsig.t_98 is not None:
                    val = tsig.t_98 - tsig.t_cmd
            elif row.quantity == '自加速时间':
                if tsig and tsig.t_55 is not None and tsig.t_98 is not None:
                    val = tsig.t_98 - tsig.t_55
            elif row.quantity == '余转时间':
                if tsig and tsig.t_coast is not None and tsig.t_zero is not None:
                    val = tsig.t_zero - tsig.t_coast
            if val is not None and np.isfinite(val):
                values[row.row_idx] = format_value(val)
            continue

        m = matches.get(row.row_idx)
        if m is None:
            continue
        src = sources.get(m.source_label)
        if src is None or not src.ok:
            continue
        try:
            data = src.get(m.channel)
        except Exception:
            continue
        tot = totals.get(m.source_label, 0.0)
        t = time_axis(m.channel.length, tot)
        if t.size == 0 or data.size == 0:
            continue
        window = _row_window(row, load_res, tsig)
        if window is None:
            continue
        w0, w1 = window
        mask = (t >= w0) & (t <= w1) & np.isfinite(data)
        if not np.any(mask):
            continue

        # 特殊：起动电压（起动电流最大时）取电流最大时刻的电压
        if (row.quantity == '起动电压' and '起动电流最大时' in row.name
                and current_match is not None and window[1] != float('inf')):
            try:
                csrc = sources.get(current_match.source_label)
                cdata = csrc.get(current_match.channel)
                ct = time_axis(current_match.channel.length,
                               totals.get(current_match.source_label, 0.0))
                cmask = (ct >= w0) & (ct <= w1) & np.isfinite(cdata)
                if np.any(cmask):
                    sub_idx = np.flatnonzero(cmask)
                    j = int(sub_idx[int(np.argmax(cdata[cmask]))])
                    tmax = float(ct[j])
                    v = float(np.interp(tmax, t, data))
                    values[row.row_idx] = format_value(v)
                    _add_curve(row.name, row.unit, t, data)
                    continue
            except Exception:
                pass

        ysel = data[mask]
        is_max = ('最大' in row.name) or ('最大' in row.sub)
        if is_max:
            v = float(np.nanmax(ysel))
        else:
            v = float(np.nanmean(ysel))
        values[row.row_idx] = format_value(v)
        _add_curve(row.name, row.unit, t, data)

    # 补充转速曲线（便于查看起动/停车时刻）
    if tsig is not None and tsig.speed_values is not None and tsig.speed_time is not None:
        label = '转速'
        if (label, '%') not in seen_curves and not any(c['name'] == label for c in curves):
            curves.append({'name': label, 'unit': '%',
                           't': tsig.speed_time, 'y': tsig.speed_values})
    return values
