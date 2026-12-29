# -*- coding: utf-8 -*-
"""业务异常体系：让各层以统一方式表达可预期的失败。"""


class SignalScapeError(Exception):
    """应用基础异常"""


class DataLoadError(SignalScapeError):
    """数据文件加载失败"""


class TdmsLoadError(DataLoadError):
    """TDMS 文件打开失败（主备两种方式均失败）"""


class ExcelLoadError(DataLoadError):
    """Excel 试验数据读取失败"""


class ExportError(SignalScapeError):
    """数据/有效值/图像导出失败"""


class AutoRecordError(SignalScapeError):
    """性能数据自动录取失败"""
