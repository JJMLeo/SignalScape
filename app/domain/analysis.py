# -*- coding: utf-8 -*-
"""领域分析计算：最近点查找、LTTB 降采样、有效值/区域统计等纯数值逻辑。

本模块不依赖界面与文件格式，可独立单元测试或供批处理脚本复用。
"""
import numpy as np

from app.core.config import Config


def nearest_index(x, value):
    """返回数组 x 中数值最接近 value 的下标（空数组返回 -1）

    时间轴通常单调递增，用二分查找替代 np.argmin(np.abs(x - value)) 的整数组
    扫描，百万点级别可快 1~2 个数量级；非升序时退回线性扫描。
    """
    n = len(x)
    if n == 0:
        return -1
    if n == 1:
        return 0
    if x[0] <= x[-1]:
        idx = int(np.searchsorted(x, value))
        if idx >= n:
            idx = n - 1
        elif idx > 0 and abs(x[idx - 1] - value) <= abs(x[idx] - value):
            idx -= 1
        return idx
    return int(np.argmin(np.abs(x - value)))


def downsample(x, y, threshold=None):
    """LTTB 降采样：保持波形特征的同时把点数压到 threshold"""
    if threshold is None:
        threshold = Config.DOWNSAMPLE_THRESHOLD
    n = len(x)
    if n <= threshold:
        return x, y
    out_x = np.empty(threshold)
    out_y = np.empty(threshold)
    out_x[0] = x[0]; out_y[0] = y[0]
    out_x[-1] = x[-1]; out_y[-1] = y[-1]
    bucket_size = (n - 2) / (threshold - 2)
    a = 0
    for i in range(threshold - 2):
        s = int(np.floor(i * bucket_size) + 1)
        e = int(np.floor((i + 1) * bucket_size) + 1)
        e = min(max(e, s + 1), n - 1)
        ns = int(np.floor((i + 1) * bucket_size) + 1)
        ne = int(np.floor((i + 2) * bucket_size) + 1)
        # 空切片的 mean 会返回 NaN，进而使 area 全 NaN、argmax 恒为 0，
        # 导致降采样结果静默失真；这里强制切片至少含一个点。
        ne = min(max(ne, ns + 1), n)
        avg_x = x[ns:ne].mean()
        avg_y = y[ns:ne].mean()
        ax, ay = x[a], y[a]
        area = np.abs((ax - avg_x) * (y[s:e] - ay) - (ax - x[s:e]) * (avg_y - ay))
        a = s + int(np.argmax(area))
        out_x[i + 1] = x[a]
        out_y[i + 1] = y[a]
    return out_x, out_y


def extract_simple_name(display_name):
    """从“文件N|通道名”形式的显示名中提取通道短名"""
    return display_name.split('|')[1] if '|' in display_name else display_name


def make_time_axis(n_points, sample_time):
    """按采样间隔（ms）生成时间轴（秒）"""
    try:
        sample_time = float(sample_time)
    except (TypeError, ValueError):
        sample_time = Config.DEFAULT_SAMPLE_TIME
    return np.arange(n_points) * sample_time / 1000.0


def calc_effective_value(original_data, channel_name, line_x, window_size,
                         decimals=6):
    """计算指定通道在 line_x 时刻的有效值字符串；无数据/超出容差返回 None。

    decimals: 返回字符串的小数位。界面标注用 2 位（简洁），
    CSV 导出保持默认 6 位（保留数据精度）。
    """
    data = (original_data or {}).get(channel_name)
    if not data or len(data['x']) == 0:
        return None
    x, y = data['x'], data['y']
    if window_size == 0.0:  # 瞬时值
        idx = nearest_index(x, line_x)
        if idx < 0 or abs(x[idx] - line_x) >= Config.NEAREST_POINT_TOLERANCE:
            return None
        return f"{y[idx]:.{decimals}f}"
    lo, hi = line_x - window_size, line_x + window_size
    if len(x) and x[0] <= x[-1]:
        # 升序时用切片取窗口，避免每次都构造全长度布尔掩码
        i0 = int(np.searchsorted(x, lo, side='left'))
        i1 = int(np.searchsorted(x, hi, side='right'))
        if i1 <= i0:
            return None
        return f"{np.mean(y[i0:i1]):.{decimals}f}"
    mask = (x >= lo) & (x <= hi)
    if not np.any(mask):
        return None
    return f"{np.mean(y[mask]):.{decimals}f}"


def get_region_statistics(original_data, channel_name, start_x, end_x):
    """计算通道在 [start_x, end_x] 区域的均值/最大/最小/点数；无数据返回 None"""
    data = (original_data or {}).get(channel_name)
    if not data:
        return None
    x_data, y_data = data['x'], data['y']
    if len(x_data) == 0:
        return None
    if x_data[0] <= x_data[-1]:
        i0 = int(np.searchsorted(x_data, start_x, side='left'))
        i1 = int(np.searchsorted(x_data, end_x, side='right'))
        region_data = y_data[i0:i1]
    else:
        region_data = y_data[(x_data >= start_x) & (x_data <= end_x)]
    if len(region_data) == 0:
        return None
    return {'mean': np.mean(region_data), 'max': np.max(region_data),
            'min': np.min(region_data), 'count': len(region_data)}


def get_original_value(original_data, channel_name, time_x):
    """取 time_x 最近采样点的原始值（4 位小数）；超出容差/无数据返回 N/A"""
    data = (original_data or {}).get(channel_name)
    if not data:
        return "N/A"
    x_data, y_data = data['x'], data['y']
    if len(x_data) == 0:
        return "N/A"
    idx = nearest_index(x_data, time_x)
    if idx < 0:
        return "N/A"
    time_diff = abs(x_data[idx] - time_x)
    return f"{float(y_data[idx]):.4f}" if time_diff <= Config.NEAREST_POINT_TOLERANCE else "N/A"
