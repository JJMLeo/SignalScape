# -*- coding: utf-8 -*-
"""Matplotlib 图表渲染：自动录取归一化曲线与截取时段高亮。"""
import numpy as np


def plot_curves(figure, curves, span=None, title='', max_curves=12, max_points=6000):
    """在 figure 上绘制归一化曲线并高亮截取时段；返回使用的曲线数"""
    figure.clear()
    ax = figure.add_subplot(111)
    if not curves:
        ax.set_title('暂无曲线数据')
        ax.set_xlabel('时间 (s)')
        return 0
    used = 0
    for c in curves[:max_curves]:
        t = np.asarray(c.get('t'), dtype=float)
        y = np.asarray(c.get('y'), dtype=float)
        if t.size == 0 or y.size == 0 or t.size != y.size:
            continue
        finite = np.isfinite(y)
        if not np.any(finite):
            continue
        ymin = float(np.nanmin(y[finite]))
        ymax = float(np.nanmax(y[finite]))
        rng = ymax - ymin
        if rng <= 0:
            yn = np.zeros_like(y)
        else:
            yn = (y - ymin) / rng
        if t.size > max_points:
            step = max(1, int(t.size // max_points))
            t2, y2 = t[::step], yn[::step]
        else:
            t2, y2 = t, yn
        label = c.get('name', '曲线')
        if c.get('unit'):
            label = '%s [%s]' % (label, c['unit'])
        ax.plot(t2, y2, linewidth=0.9, label=label)
        used += 1
    if span is not None and span[0] is not None and span[1] is not None:
        ax.axvspan(span[0], span[1], color='#ffa94d', alpha=0.25, label='截取时段')
        ax.axvline(span[0], color='#e8590c', linestyle='--', linewidth=0.8)
        ax.axvline(span[1], color='#e8590c', linestyle='--', linewidth=0.8)
    ax.set_xlabel('时间 (s)')
    ax.set_ylabel('归一化幅值')
    if title:
        ax.set_title(title, fontsize=10)
    if used > 0:
        ax.legend(loc='upper right', fontsize=7, ncol=2)
    ax.grid(True, alpha=0.3)
    try:
        figure.tight_layout()
    except Exception:
        pass
    return used
