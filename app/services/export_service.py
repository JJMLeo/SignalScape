# -*- coding: utf-8 -*-
"""应用服务层：导出服务。

统一封装原始数据 CSV、有效值/录取线 CSV 与格式化图表保存，界面层只需收集
参数表格数据并调用本服务，格式规则位于 ``app.infrastructure``。
"""
from app.infrastructure.csv_exporter import (
    export_data_csv as _export_data_csv,
    export_effective_values_csv as _export_effective_values_csv,
)
from app.infrastructure.figure_exporter import save_figure as _save_figure


def export_data_csv(file_path, original_data, sample_time_map):
    return _export_data_csv(file_path, original_data, sample_time_map)


def export_effective_values_csv(file_path, rows, original_data, **kwargs):
    return _export_effective_values_csv(file_path, rows, original_data, **kwargs)


def save_figure(figure, file_path, dpi=300):
    return _save_figure(figure, file_path, dpi=dpi)


class ExportService:
    """数据/图表导出应用服务"""

    def export_channel_data_csv(self, file_path, original_data, sample_time_map):
        return export_data_csv(file_path, original_data, sample_time_map)

    def export_effective_values_csv(self, file_path, rows, original_data, **kwargs):
        return export_effective_values_csv(file_path, rows, original_data, **kwargs)

    def export_figure(self, figure, file_path, dpi=300):
        return save_figure(figure, file_path, dpi=dpi)


__all__ = [
    'ExportService', 'export_data_csv', 'export_effective_values_csv',
    'save_figure',
]
