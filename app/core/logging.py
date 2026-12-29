# -*- coding: utf-8 -*-
"""日志、警告与运行环境初始化。"""
import logging
import os
import sys
import warnings

logger = logging.getLogger("SignalScape")

_configured = False


def configure_logging():
    """初始化日志与全局警告策略（幂等）。

    - Windows 下强制控制台 UTF-8（打包后 stdin/stdout/stderr 可能为 None）；
    - 默认仅挂 NullHandler，打包运行时可按需追加文件 handler；
    - 屏蔽已知第三方噪音，保留 RuntimeWarning 并统一汇入 logging。
    """
    global _configured
    if _configured:
        return
    _configured = True

    if sys.platform == 'win32':
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if stream is not None:
                try:
                    stream.reconfigure(encoding='utf-8', errors='ignore')
                except Exception:
                    pass
        os.environ['PYTHONUTF8'] = '1'

    if not any(isinstance(h, logging.NullHandler) for h in logger.handlers):
        logger.addHandler(logging.NullHandler())

    for category in (DeprecationWarning, PendingDeprecationWarning,
                     ImportWarning, ResourceWarning, UserWarning):
        warnings.filterwarnings("ignore", category=category)
    warnings.filterwarnings("ignore", message=".*tight_layout.*")
    warnings.filterwarnings("ignore", message=".*More than \\d+ figures.*")
    logging.captureWarnings(True)
    os.environ['PIL_WARNINGS'] = '0'
