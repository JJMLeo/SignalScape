# -*- coding: utf-8 -*-
"""参数/通道名称归一化、模式标题解析与数值格式化。"""
import re

import numpy as np


_SPACE_RE = re.compile(r'\s+')
_PAREN_RE = re.compile(r'（.*?）|\(.*?\)')
_LATIN_TAIL_RE = re.compile(r'[A-Za-z][A-Za-z0-9_.]*$')
_NUM_RE = re.compile(r'-?\d+(?:\.\d+)?')


def _channel_name_norm(name):
    """通道/参数名归一化：去空格、去括号及单位"""
    s = _SPACE_RE.sub('', name or '')
    s = _PAREN_RE.sub('', s)
    return s


def normalize_param(name):
    """把记录表“测试参数”名称归一化为数量名（用于匹配通道）。"""
    s = _SPACE_RE.sub('', name or '')
    s = _PAREN_RE.sub('', s)
    s = _LATIN_TAIL_RE.sub('', s)
    s = s.replace('稳态工作时', '')
    s = s.replace('最大值', '')
    if s.startswith('振动'):
        s = '振动'
    return s


def format_value(v):
    """试验值格式化（统一两位小数）"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ''
    if not np.isfinite(f):
        return ''
    return '%.2f' % f

_MODE_TITLE_RE = re.compile(r'(?:附\s*表\s*\d+)?\s*(.+?)\s*模式\s*试验记录表')


def extract_mode_from_title(title):
    m = _MODE_TITLE_RE.search(title or '')
    if m:
        return m.group(1).strip()
    return (title or '').strip()
