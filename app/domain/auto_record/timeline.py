# -*- coding: utf-8 -*-
"""时间轴生成、穿越时刻求解与采样间隔估算。"""
import numpy as np

from app.domain.auto_record.constants import MIN_INTERVAL_MS


def total_seconds(primary_len, interval_ms):
    """按主采样通道点数与采样间隔计算文件总时长（秒）"""
    try:
        return max(int(primary_len), 0) * float(interval_ms) / 1000.0
    except (TypeError, ValueError):
        return 0.0


def time_axis(length, total_s):
    """生成某通道的时间轴：同一文件内的通道按各自点数分摊总时长"""
    n = int(length or 0)
    if n <= 0:
        return np.zeros(0, dtype=float)
    if n == 1:
        return np.zeros(1, dtype=float)
    return np.arange(n, dtype=float) * (float(total_s) / float(n))


def crossing_time(t, y, level, rising=True, after=0.0):
    """线性插值求 after 之后首次穿越 level 的时刻；找不到返回 None"""
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    n = min(len(t), len(y))
    if n < 2:
        return None
    i0 = int(np.searchsorted(t[:n], after))
    i0 = max(0, min(i0, n - 2))
    a = y[i0:n - 1]
    b = y[i0 + 1:n]
    if rising:
        mask = (a < level) & (b >= level) & np.isfinite(a) & np.isfinite(b)
    else:
        mask = (a > level) & (b <= level) & np.isfinite(a) & np.isfinite(b)
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return None
    i = int(idx[0]) + i0
    a1, b1 = float(y[i]), float(y[i + 1])
    f = 0.0 if a1 == b1 else (level - a1) / (b1 - a1)
    f = min(max(f, 0.0), 1.0)
    return float(t[i] + f * (t[i + 1] - t[i]))


def first_rising_edge(t, y, threshold=0.5):
    """二值信号 0→1 的上升沿时刻；若全程>阈值则返回首个时刻；找不到返回 None"""
    y = np.asarray(y, dtype=float)
    t = np.asarray(t, dtype=float)
    n = min(len(t), len(y))
    if n == 0:
        return None
    if n == 1:
        return float(t[0]) if y[0] > threshold else None
    idx = np.flatnonzero((y[:n - 1] < threshold) & (y[1:n] >= threshold))
    if idx.size:
        return float(t[int(idx[0]) + 1])
    gt = np.flatnonzero(y[:n] > threshold)
    if gt.size:
        return float(t[int(gt[0])])
    return None


def interp_clean(x, y, xq):
    """忽略 NaN 的线性插值"""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    xq = np.asarray(xq, dtype=float)
    good = np.isfinite(x) & np.isfinite(y)
    if not np.any(good):
        return np.full(xq.shape, np.nan)
    xs = x[good]
    ys = y[good]
    if xs.size == 1:
        return np.full(xq.shape, ys[0])
    return np.interp(xq, xs, ys)


def estimate_intervals(ctrl_primary_len, bench_primary_len, min_interval_ms=MIN_INTERVAL_MS):
    """估算两文件采样间隔（ms）。

    规则：点数多（采样更密）的文件取最小间隔 20ms，另一文件按点数反比估算，
    使两文件覆盖相同总时长。
    """
    nc = max(int(ctrl_primary_len or 0), 1)
    nb = max(int(bench_primary_len or 0), 1)
    if nc >= nb:
        dtc = float(min_interval_ms)
        dtb = float(min_interval_ms) * nc / nb
    else:
        dtb = float(min_interval_ms)
        dtc = float(min_interval_ms) * nb / nc
    return dtc, dtb
