# -*- coding: utf-8 -*-
"""应用服务层：性能数据自动录取用例编排。

组合领域规则（app.domain.auto_record）、数据源（app.data.tdms_source）与
基础设施（docx 读写、图表渲染），向界面层提供稳定的用例级 API。
"""
import os
from collections import OrderedDict

from app.data.tdms_source import TdmsSource
from app.domain.auto_record import (
    AutoRecordOutcome, ChannelInfo, ChannelMatch, LoadWindowResult,
    RecordRow, RecordTable, Requirement, TimeSignals, compute_values,
    estimate_intervals, find_load_window, match_channel, normalize_param,
    resolve_time_signals, select_mode_table, format_value,
)
from app.infrastructure.chart_renderer import plot_curves
from app.infrastructure.docx_record import fill_record_docx, parse_record_docx
from app.infrastructure.figure_exporter import save_figure


def run_auto_record(ctrl_path, bench_path, docx_path, mode=None,
                    ctrl_ms=None, bench_ms=None,
                    channel_overrides=None, requirement_overrides=None,
                    outcome=None):
    """自动录取的总入口。

    ctrl_ms / bench_ms: 采样间隔（ms）；None 则自动估算。
    channel_overrides: {row_idx: (source_label, ChannelInfo)} 或 {row_idx: ChannelMatch}
    requirement_overrides: {row_idx: Requirement 或 文本}
    返回 AutoRecordOutcome（不抛异常，错误放 error）。
    """
    if outcome is None:
        outcome = AutoRecordOutcome()
    outcome.error = ''
    outcome.ok = False
    outcome.warnings = []
    outcome.values = {}
    outcome.curves = []
    outcome.matches = {}
    try:
        if not os.path.isfile(ctrl_path or ''):
            raise ValueError('控制器数据文件不存在: %s' % ctrl_path)
        if not os.path.isfile(bench_path or ''):
            raise ValueError('台架数据文件不存在: %s' % bench_path)
        if not os.path.isfile(docx_path or ''):
            raise ValueError('记录表格文件不存在: %s' % docx_path)
        tables = parse_record_docx(docx_path)
        if not tables:
            raise ValueError('记录表格中未解析到参数表')
        outcome.tables = tables

        # 复用已打开且路径一致的 TDMS 数据源（界面调整映射/要求值后免重开大文件）
        def _same_path(src, path):
            if src is None or not getattr(src, 'ok', False):
                return False
            try:
                return (os.path.normcase(os.path.abspath(src.path))
                        == os.path.normcase(os.path.abspath(path)))
            except Exception:
                return False

        if _same_path(outcome.ctrl, ctrl_path):
            ctrl = outcome.ctrl
        else:
            if outcome.ctrl is not None:
                try:
                    outcome.ctrl.close()
                except Exception:
                    pass
            ctrl = TdmsSource(ctrl_path)
            outcome.ctrl = ctrl
        if _same_path(outcome.bench, bench_path):
            bench = outcome.bench
        else:
            if outcome.bench is not None:
                try:
                    outcome.bench.close()
                except Exception:
                    pass
            bench = TdmsSource(bench_path)
            outcome.bench = bench
        if not ctrl.ok:
            raise RuntimeError('读取控制器数据失败: %s' % ctrl.error)
        if not bench.ok:
            raise RuntimeError('读取台架数据失败: %s' % bench.error)

        if ctrl_ms is None or bench_ms is None:
            cdt, bdt = estimate_intervals(ctrl.primary_length(), bench.primary_length())
            if ctrl_ms is None:
                ctrl_ms = cdt
            if bench_ms is None:
                bench_ms = bdt
        ctrl_ms = float(ctrl_ms)
        bench_ms = float(bench_ms)
        outcome.ctrl_ms = ctrl_ms
        outcome.bench_ms = bench_ms

        table = select_mode_table(tables, mode, ctrl.name, bench.name)
        if table is None:
            raise ValueError('未找到匹配的试验记录表')
        outcome.table = table
        sources = OrderedDict([('控制器', ctrl), ('台架', bench)])
        intervals = {'控制器': ctrl_ms, '台架': bench_ms}

        # 通道匹配（修正值行也匹配：其数值要求值用作载荷时段判据；填值仍跳过）
        # 修正值行优先复用同一数量名“实测值行”的通道，保证判据与记录参数同源
        matches = {}
        base_matches = {}
        for row in table.rows:
            if row.is_time_quantity or row.skip:
                continue
            m = match_channel(row, ctrl, bench)
            if m is not None:
                matches[row.row_idx] = m
                base_matches.setdefault(row.quantity, m)
        for row in table.rows:
            if row.is_time_quantity or not row.skip:
                continue
            m = base_matches.get(row.quantity)
            if m is None:
                m = match_channel(row, ctrl, bench)
            if m is not None:
                matches[row.row_idx] = m
        # 用户手动指定映射（值为 None 表示强制不匹配该行）
        if channel_overrides:
            for row_idx, val in channel_overrides.items():
                try:
                    if val is None:
                        matches.pop(row_idx, None)
                        continue
                    if isinstance(val, ChannelMatch):
                        matches[row_idx] = val
                    else:
                        src_label, ci = val
                        matches[row_idx] = ChannelMatch(src_label, ci, 999.0)
                except Exception:
                    pass
        outcome.matches = matches

        # 要求值覆盖（界面可编辑要求值）
        requirements = {}
        if requirement_overrides:
            for row_idx, rv in requirement_overrides.items():
                if isinstance(rv, Requirement):
                    requirements[row_idx] = rv
                elif isinstance(rv, str):
                    requirements[row_idx] = Requirement(rv)

        load_res = find_load_window(table, sources, intervals, matches, requirements)
        outcome.load_result = load_res
        tsig = resolve_time_signals(table, sources, intervals, matches)
        outcome.time_signals = tsig
        if tsig.warnings:
            outcome.warnings.extend(tsig.warnings)
        if load_res.message:
            outcome.warnings.append(load_res.message)
        for s in load_res.skipped:
            outcome.warnings.append('跳过载荷判据: ' + s)

        curves = []
        values = compute_values(table, sources, intervals, matches, load_res, tsig, curves)
        outcome.values = values
        outcome.curves = curves
        outcome.ok = True
    except Exception as e:
        outcome.error = '%s: %s' % (type(e).__name__, e)
        outcome.ok = False
    return outcome


class AutoRecordService:
    """性能数据自动录取应用服务（界面层只依赖此类，不直接触碰领域内部实现）。"""

    def parse_tables(self, docx_path):
        return parse_record_docx(docx_path)

    def select_mode(self, tables, mode=None, ctrl_name='', bench_name=''):
        return select_mode_table(tables, mode, ctrl_name, bench_name)

    def run_auto_record(self, *args, **kwargs):
        return run_auto_record(*args, **kwargs)

    def fill_docx(self, template_path, table, values_by_row, output_path):
        return fill_record_docx(template_path, table, values_by_row, output_path)

    def plot_curves(self, figure, curves, span=None, title=''):
        return plot_curves(figure, curves, span=span, title=title)

    def save_plot(self, figure, output_path, dpi=150):
        return save_figure(figure, output_path, dpi=dpi)
