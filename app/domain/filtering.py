# -*- coding: utf-8 -*-
"""领域规则：通道关键词过滤（由「导入选项」中的故障/保留/预留/备用/空闲/删除开关控制）。"""
from app.core.config import Config


def should_exclude_channel(channel_name, keyword_flags):
    """判断通道名是否应被关键词过滤排除。

    keyword_flags: {DataManager 属性名: bool}，对应 Config.KEYWORD_FILTERS；
    参数名包含启用关键字时在导入阶段即排除（不读通道数据）。
    """
    for attr_name, keyword in Config.KEYWORD_FILTERS.items():
        if keyword_flags.get(attr_name, True) and keyword in channel_name:
            return True
    return False
