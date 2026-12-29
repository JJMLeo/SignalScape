# -*- coding: utf-8 -*-
"""CSV 导出适配：原始数据分组 CSV 与有效值/录取线 CSV（UTF-8 带 BOM）。"""
import csv

from app.core.config import Config
from app.domain.analysis import calc_effective_value, extract_simple_name


def export_data_csv(file_path, original_data, sample_time_map):
    """按采样间隔分组导出原始数据为 UTF-8（带 BOM）CSV。

    同组列出时间列与该组通道列，不同采样间隔通道组之间以空列分隔；
    时间与数值均保留 6 位小数。
    """
    if not original_data:
        return
    groups = {}
    for channel_name, channel_data in original_data.items():
        sample_time = sample_time_map.get(channel_name, Config.DEFAULT_SAMPLE_TIME)
        display_name = extract_simple_name(channel_name)
        groups.setdefault(sample_time, []).append({
            'name': display_name, 'data': channel_data['y'],
            'length': len(channel_data['y'])
        })

    with open(file_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
        writer = csv.writer(csvfile)
        headers = []
        group_info = []
        sorted_sample_times = sorted(groups.keys())
        for sample_time in sorted_sample_times:
            channels = groups[sample_time]
            if headers:
                headers.append("")
            headers.append(f"时间({sample_time}ms)")
            headers.extend(ch['name'] for ch in channels)
            group_info.append({
                'sample_time': sample_time, 'channels': channels,
                'max_length': max(ch['length'] for ch in channels)
            })
        writer.writerow(headers)
        overall_max_length = max((info['max_length'] for info in group_info), default=0)
        for i in range(overall_max_length):
            row = []
            for info in group_info:
                if row:
                    row.append("")
                sample_time = info['sample_time']
                channels = info['channels']
                if i < info['max_length']:
                    row.append(f"{i * sample_time / 1000.0:.6f}")
                    for channel in channels:
                        if i < channel['length']:
                            row.append(f"{channel['data'][i]:.6f}")
                        else:
                            row.append("")
                else:
                    row.append("")
                    for _ in channels:
                        row.append("")
            writer.writerow(row)


def export_effective_values_csv(file_path, rows, original_data,
                                red_line_x=None, blue_line_x=None,
                                record_lines=None, effective_value_window=10.0,
                                include_red=None, include_blue=None):
    """导出有效值 CSV（红/蓝轴数值与有效值、数据录取线有效值）。

    rows: 参数行列表，每项为 dict：
        display_name / legend_name / red_value / red_effective /
        blue_value / blue_effective
    数据录取线按时刻先后排序，行名内嵌时刻（如 ``数据录取1有效值(3.456s)``）。
    """
    has_red_line = (red_line_x is not None) if include_red is None else bool(include_red)
    has_blue_line = (blue_line_x is not None) if include_blue is None else bool(include_blue)
    record_xs = sorted(rec['x'] for rec in (record_lines or []))

    with open(file_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
        writer = csv.writer(csvfile)
        parameter_names = []
        red_values, red_effective_values = [], []
        blue_values, blue_effective_values = [], []
        record_effective_values = [[] for _ in record_xs]
        for row in rows:
            display_name = row.get('display_name', '')
            if not display_name:
                continue
            legend_name = (row.get('legend_name') or '').strip()
            if not legend_name:
                legend_name = extract_simple_name(display_name)
            parameter_names.append(legend_name)
            if has_red_line:
                red_values.append(row.get('red_value', ''))
                red_effective_values.append(row.get('red_effective', ''))
            if has_blue_line:
                blue_values.append(row.get('blue_value', ''))
                blue_effective_values.append(row.get('blue_effective', ''))
            for j, rx in enumerate(record_xs):
                eff = calc_effective_value(original_data, display_name, rx,
                                           effective_value_window)
                record_effective_values[j].append(eff if eff is not None else "N/A")
        writer.writerow(["参数名称"] + parameter_names)
        if has_red_line:
            writer.writerow([f"红轴数值({red_line_x:.3f}s)"] + red_values)
            writer.writerow([f"红轴有效值({red_line_x:.3f}s)"] + red_effective_values)
        if has_blue_line:
            writer.writerow([f"蓝轴数值({blue_line_x:.3f}s)"] + blue_values)
            writer.writerow([f"蓝轴有效值({blue_line_x:.3f}s)"] + blue_effective_values)
        for j, rx in enumerate(record_xs):
            writer.writerow([f"数据录取{j + 1}有效值({rx:.3f}s)"] + record_effective_values[j])
