# -*- coding: utf-8 -*-
"""格式化图表保存适配（统一 DPI 与裁剪留白）。"""


def save_figure(figure, file_path, dpi=300):
    """保存 Matplotlib Figure（默认 300 DPI、自动裁剪留白）"""
    figure.savefig(file_path, dpi=dpi, bbox_inches='tight')
