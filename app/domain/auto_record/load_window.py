# -*- coding: utf-8 -*-
"""载荷满足时段求解：多条件交集的最长连续满足区间。"""
from collections import OrderedDict

import numpy as np

from app.domain.auto_record.constants import LOAD_PARAM_QUANTITIES, MIN_INTERVAL_MS
from app.domain.auto_record.models import LoadWindowResult
from app.domain.auto_record.timeline import total_seconds, time_axis, interp_clean


def find_load_window(table, sources, intervals, matches, requirements=None):
    """求同时满足引气流量 / 引气压力 / 驱动辅助发电机轴功率要求值的最长连续时段。

    只使用“要求值”可解析为数值范围的行；实测/注X 行跳过（记入 skipped）。
    返回 LoadWindowResult（永不抛异常）。
    """
    res = LoadWindowResult()
    conds = []
    # 同一数量名可能有多行：实测值行要求值为“注X）”，修正值行才是数值范围。
    # 优先取非修正行；同一数量名只采纳一个数值要求作为判据。
    non_numeric_notes = OrderedDict()
    numeric_quantities = set()
    ordered_rows = sorted(table.rows, key=lambda r: 1 if r.skip else 0)
    for row in ordered_rows:
        if row.is_time_quantity:
            continue
        if row.quantity not in LOAD_PARAM_QUANTITIES:
            continue
        req = (requirements or {}).get(row.row_idx, row.requirement)
        if not req.numeric:
            if row.quantity not in non_numeric_notes:
                non_numeric_notes[row.quantity] = '%s（要求值“%s”非数值范围）' % (
                    row.display_name(), row.req_text)
            continue
        if row.quantity in numeric_quantities:
            continue
        m = matches.get(row.row_idx)
        if m is None:
            non_numeric_notes.setdefault(
                row.quantity, '%s（未匹配到通道）' % row.display_name())
            continue
        src = sources.get(m.source_label)
        if src is None or not src.ok:
            non_numeric_notes.setdefault(
                row.quantity, '%s（数据源不可用）' % row.display_name())
            continue
        numeric_quantities.add(row.quantity)
        conds.append((row, req, m, src))
    for q, note in non_numeric_notes.items():
        if q not in numeric_quantities:
            res.skipped.append(note)
    if not conds:
        res.message = '没有可用于判定载荷时段的参数（要求值均非数值范围）'
        return res

    try:
        totals = {}
        for label, src in sources.items():
            if src is not None and src.ok and label in intervals:
                totals[label] = total_seconds(src.primary_length(), intervals[label])
        steps = []
        t_ends = []
        for row, req, m, src in conds:
            tot = totals.get(m.source_label, 0.0)
            n = max(m.channel.length, 1)
            if tot <= 0:
                continue
            steps.append(tot / n)
            t_ends.append(tot)
        if not steps:
            res.message = '无法确定采样时间轴'
            return res
        step = min(steps)
        if step <= 0:
            step = MIN_INTERVAL_MS / 1000.0
        t_end = min(t_ends)
        grid = np.arange(0.0, t_end, step)
        if grid.size < 2:
            res.message = '数据长度不足'
            return res
        mask = np.ones(grid.size, dtype=bool)
        for row, req, m, src in conds:
            tot = totals.get(m.source_label, 0.0)
            data = src.get(m.channel)
            t = time_axis(m.channel.length, tot)
            vals = interp_clean(t, data, grid)
            ok = req.satisfies(vals)
            mask &= ok
            finite = vals[np.isfinite(vals)]
            frac = float(np.count_nonzero(ok)) / float(grid.size)
            res.conditions.append({
                'row': row,
                'quantity': row.quantity,
                'requirement': req,
                'matched': m,
                'fraction': frac,
                'vmin': float(np.min(finite)) if finite.size else float('nan'),
                'vmax': float(np.max(finite)) if finite.size else float('nan'),
            })
        if not mask.any():
            details = []
            for c in res.conditions:
                details.append('%s %s: 满足 %.0f%%, 范围[%.3g, %.3g]' % (
                    c['row'].display_name(), c['requirement'].text,
                    c['fraction'] * 100.0, c['vmin'], c['vmax']))
            res.message = '未找到同时满足全部要求值范围的时间段；' + '；'.join(details)
            return res
        edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(int), [0]))))
        starts = edges[0::2]
        ends = edges[1::2] - 1
        lengths = ends - starts + 1
        i = int(np.argmax(lengths))
        i0, i1 = int(starts[i]), int(ends[i])
        res.t0 = float(grid[i0])
        res.t1 = min(float(t_end), float(grid[i1] + step))
        res.duration = res.t1 - res.t0
        res.ok = True
        res.message = '载荷满足时段: %.2f s ~ %.2f s（时长 %.2f s）' % (
            res.t0, res.t1, res.duration)
    except Exception as e:
        res.message = '求解载荷时段失败: %s: %s' % (type(e).__name__, e)
    return res
