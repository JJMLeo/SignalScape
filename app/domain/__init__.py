# -*- coding: utf-8 -*-
"""领域层：纯业务规则与计算，不依赖 PySide2/Qt 与具体文件格式。"""
from app.domain import analysis, filtering, auto_record

__all__ = ['analysis', 'filtering', 'auto_record']
