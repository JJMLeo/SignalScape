# -*- coding: utf-8 -*-
"""自动录取领域模型：要求值、记录表、通道/载荷/时序/结果对象。"""
import re

import numpy as np

from app.domain.auto_record.constants import TIME_QUANTITIES
from app.domain.auto_record.naming import (
    _SPACE_RE, _NUM_RE, normalize_param, extract_mode_from_title,
)

DEFAULT_COLS = {'seq': 0, 'name': 1, 'sub': 2, 'unit': 3,
                'req': 4, 'value': 5, 'remark': 6}


class Requirement:
    """要求值文本的数值化解析结果。

    支持：``20～30``（范围）、``300±30``（公差）、``≤270`` / ``≥25``、
    单值；``实测`` / ``注5）`` 等非数值文本 kind='none'。
    """

    def __init__(self, text=''):
        self.text = (text or '').strip()
        self.kind = 'none'
        self.lo = None
        self.hi = None
        self._parse()

    def _parse(self):
        s = _SPACE_RE.sub('', self.text)
        if not s:
            return
        if '实测' in s or '注' in s:
            return
        # 20～30 / 20-30
        m = re.fullmatch(r'(-?\d+(?:\.\d+)?)[～~〜\-—](-?\d+(?:\.\d+)?)', s)
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            self.lo, self.hi = min(a, b), max(a, b)
            self.kind = 'range'
            return
        # 300±30
        m = re.fullmatch(r'(-?\d+(?:\.\d+)?)±(-?\d+(?:\.\d+)?)', s)
        if m:
            c, d = float(m.group(1)), float(m.group(2))
            self.lo, self.hi = c - d, c + d
            self.kind = 'tol'
            return
        # ≤270 / <270 / ≥25 / >25
        m = re.fullmatch(r'(≤|<=|<|≥|>=|>)(\d+(?:\.\d+)?)', s)
        if m:
            v = float(m.group(2))
            if m.group(1) in ('≤', '<=', '<'):
                self.hi = v
            else:
                self.lo = v
            self.kind = 'bound'
            return
        # 纯数值：视作精确值
        if _NUM_RE.fullmatch(s):
            v = float(s)
            self.lo = v
            self.hi = v
            self.kind = 'eq'

    @property
    def numeric(self):
        return self.lo is not None or self.hi is not None

    def satisfies(self, values):
        arr = np.asarray(values, dtype=float)
        ok = np.isfinite(arr)
        if self.lo is not None:
            ok &= arr >= self.lo
        if self.hi is not None:
            ok &= arr <= self.hi
        return ok

    def __repr__(self):
        return 'Requirement(%r, kind=%s, lo=%s, hi=%s)' % (
            self.text, self.kind, self.lo, self.hi)


class RecordRow:
    """记录表中的一个数据行"""

    def __init__(self, table_idx, row_idx, seq, name, sub, unit, req_text, remark, section):
        self.table_idx = table_idx
        self.row_idx = row_idx
        self.seq = seq
        self.name = name
        self.sub = sub or ''
        self.unit = unit or ''
        self.req_text = req_text or ''
        self.remark = remark or ''
        self.section = section or ''
        self.requirement = Requirement(self.req_text)
        self.quantity = normalize_param(self.name)
        self.mapping = None

    @property
    def is_bench(self):
        return '台架' in self.remark

    @property
    def source_label(self):
        return '台架' if self.is_bench else '控制器'

    @property
    def variant(self):
        """实测 / 修正 / 其它子项（稳态、载荷变动时…）"""
        if '实测' in self.sub:
            return '实测'
        if '修正' in self.sub:
            return '修正'
        return self.sub

    @property
    def skip(self):
        """修正值行不填（只填实测值）"""
        return self.variant == '修正'

    @property
    def is_time_quantity(self):
        return self.quantity in TIME_QUANTITIES

    def display_name(self):
        if self.sub and self.sub != self.name:
            return '%s %s' % (self.name, self.sub)
        return self.name

    def __repr__(self):
        return 'RecordRow(seq=%s, name=%r, sub=%r, req=%r, remark=%r)' % (
            self.seq, self.name, self.sub, self.req_text, self.remark)


class RecordTable:
    """一个工作模式的试验记录表"""

    def __init__(self, index, title, rows, notes, doc_index=None, cols=None):
        self.index = index
        self.doc_index = index if doc_index is None else doc_index
        self.title = title
        self.mode = extract_mode_from_title(title)
        self.rows = rows
        self.notes = notes
        self.cols = dict(DEFAULT_COLS)
        if cols:
            self.cols.update(cols)

    @property
    def value_col(self):
        """记录表中“试验值”列的网格列下标"""
        return self.cols.get('value', 5)

    def __repr__(self):
        return 'RecordTable(index=%d, doc_index=%d, mode=%r, rows=%d)' % (
            self.index, self.doc_index, self.mode, len(self.rows))


class ChannelInfo:
    __slots__ = ('group', 'name', 'length')

    def __init__(self, group, name, length):
        self.group = group
        self.name = name
        self.length = length

    @property
    def key(self):
        return (self.group, self.name)

    @property
    def display(self):
        return '%s/%s' % (self.group, self.name)

    def __repr__(self):
        return 'ChannelInfo(%r, %r, %d)' % (self.group, self.name, self.length)


class ChannelMatch:
    """记录行 → 通道 的匹配结果"""

    def __init__(self, source_label, channel, score=0.0):
        self.source_label = source_label
        self.channel = channel
        self.score = score

    @property
    def display(self):
        return self.channel.display

    def __repr__(self):
        return 'ChannelMatch(%s, %s)' % (self.source_label, self.channel.display)


class LoadWindowResult:
    def __init__(self):
        self.ok = False
        self.t0 = None
        self.t1 = None
        self.conditions = []   # dict: quantity, row, requirement, fraction, vmin, vmax, matched
        self.skipped = []      # 无法判定的参数说明
        self.message = ''
        self.duration = 0.0


class TimeSignals:
    def __init__(self):
        self.speed_source = ''
        self.speed_channel = None
        self.cmd_source = ''
        self.cmd_channel = None
        self.t_cmd = None
        self.t_55 = None
        self.t_98 = None
        self.t_coast = None
        self.t_zero = None
        self.speed_values = None
        self.speed_time = None
        self.warnings = []


class AutoRecordOutcome:
    """一次自动录取的完整结果（供界面/测试使用）"""

    def __init__(self):
        self.ok = False
        self.error = ''
        self.tables = []
        self.table = None
        self.ctrl = None
        self.bench = None
        self.ctrl_ms = None
        self.bench_ms = None
        self.matches = {}
        self.load_result = None
        self.time_signals = None
        self.values = {}
        self.curves = []
        self.warnings = []

    def close(self):
        for src in (self.ctrl, self.bench):
            try:
                if src is not None:
                    src.close()
            except Exception:
                pass
