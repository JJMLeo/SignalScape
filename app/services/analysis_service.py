# -*- coding: utf-8 -*-
"""应用服务层：分析计算服务。

界面层通过本服务使用有效值、区域统计、最近点/原始值、降采样与时间轴等能力，
业务实现位于 ``app.domain.analysis``。
"""
from app.domain import analysis as _analysis


class AnalysisService:
    """分析计算 facade（无状态，方法均为静态调用）"""

    nearest_index = staticmethod(_analysis.nearest_index)
    downsample = staticmethod(_analysis.downsample)
    extract_simple_name = staticmethod(_analysis.extract_simple_name)
    make_time_axis = staticmethod(_analysis.make_time_axis)
    calc_effective_value = staticmethod(_analysis.calc_effective_value)
    get_region_statistics = staticmethod(_analysis.get_region_statistics)
    get_original_value = staticmethod(_analysis.get_original_value)


__all__ = ['AnalysisService']
