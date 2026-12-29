# -*- coding: utf-8 -*-
"""SignalScape 应用包（分层架构）。

分层与依赖方向（上层依赖下层，下层不依赖上层）：

- ``app.core``            内核层：版本号、全局配置、日志初始化、业务异常；
- ``app.domain``          领域层：纯业务规则与计算（有效值/统计/降采样、通道筛选、
                          性能数据自动录取的解析/匹配/载荷时段/时序计算）；
- ``app.data``            数据访问层：TDMS/Excel 读取适配、通道仓库与缓存；
- ``app.infrastructure``  基础设施层：CSV 导出、Matplotlib 图表渲染/保存、docx 读写；
- ``app.services``        应用服务层：编排用例（分析服务、导出服务、自动录取服务）；
- ``app.ui``              表示层：PySide2 主窗口、视图、控件、对话框与主题。

根目录 ``SignalScape.py`` 为启动入口与兼容导出层。
"""
from app.core.logging import configure_logging, logger

configure_logging()

from app.version import (  # noqa: E402
    APP_VERSION_MAJOR, APP_VERSION_MINOR, APP_VERSION_PATCH,
    APP_VERSION, APP_NAME, APP_FULL_NAME,
)

__all__ = [
    'APP_VERSION_MAJOR', 'APP_VERSION_MINOR', 'APP_VERSION_PATCH',
    'APP_VERSION', 'APP_NAME', 'APP_FULL_NAME', 'logger',
]
