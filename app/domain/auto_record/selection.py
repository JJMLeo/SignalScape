# -*- coding: utf-8 -*-
"""工作模式与试验记录表选择。"""
from collections import OrderedDict

from app.domain.auto_record.constants import MODE_KEYWORDS


def select_mode_table(tables, mode=None, ctrl_name='', bench_name=''):
    """选定工作模式对应的 RecordTable。

    mode 可为 None（按文件名关键词自动匹配）、模式名字符串或表序号。
    """
    if not tables:
        return None
    if isinstance(mode, int):
        return tables[mode] if 0 <= mode < len(tables) else tables[0]
    if isinstance(mode, str) and mode:
        for t in tables:
            if mode == t.mode or mode in t.mode or t.mode in mode:
                return t
        # 按关键词猜
        scores = _score_mode_keywords('%s %s' % (ctrl_name, bench_name), tables)
        if scores:
            return tables[sorted(scores.items(), key=lambda kv: -kv[1])[0][0]]
    text = '%s %s' % (ctrl_name or '', bench_name or '')
    scores = _score_mode_keywords(text, tables)
    if scores:
        best_idx = sorted(scores.items(), key=lambda kv: -kv[1])[0][0]
        if scores[best_idx] > 0:
            return tables[best_idx]
    return tables[0]


def _score_mode_keywords(text, tables):
    """对每张表按模式关键词在给定文本中命中长度打分"""
    text = text or ''
    scores = OrderedDict()
    for t in tables:
        kws = MODE_KEYWORDS.get(t.mode)
        if not kws:
            # 未知模式名：把模式名本身拆词
            kws = [t.mode]
        sc = 0
        for kw in kws:
            if kw and kw in text:
                sc += len(kw)
        scores[t.index] = sc
    return scores
