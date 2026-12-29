# -*- coding: utf-8 -*-
"""记录行参数与 TDMS 通道的启发式匹配（关键词/别名 + 数值要求吻合度）。"""
import numpy as np

from app.domain.auto_record.constants import EXCLUDED_MARKERS
from app.domain.auto_record.models import ChannelMatch
from app.domain.auto_record.naming import _channel_name_norm


CHANNEL_HINTS = {
    '环境压力': {
        '台架': ['环境压力', 'IPU进气总压', '气源压力', '厂区气源压力'],
        '控制器': ['APU进口压力(kPa)', 'APU进口压力'],
    },
    '环境温度': {
        '台架': ['环境温度', '厂区气源温度', 'IPU进气总温1'],
        '控制器': ['APU进口温度(℃)', 'APU进口温度'],
    },
    '进气温度': {
        '台架': ['IPU进气总温1', 'IPU进气总温', '进气温度'],
        '控制器': ['APU进口温度(℃)', 'APU进口温度'],
    },
    '起动电压': {
        '台架': ['[LAN]APSC供电电压', 'APSC供电电压', 'IPU发电机负载电压'],
        '控制器': ['APSC供电电压'],
    },
    '起动电流': {
        '台架': ['IPU发电机负载电流', '[LAN]APSC供电电流', 'APSC供电电流'],
        '控制器': ['功率输出用电电流监控(A)', '功率输出用电电流监控'],
    },
    '振动': {
        '台架': ['IPU振动(g)', '左AMAD振动(g)', '右AMAD振动(g)'],
        '控制器': ['IPU振动(g)', '左AMAD振动(g)', '右AMAD振动(g)'],
    },
    '排气温度': {
        '台架': ['IPU排气温度1', 'IPU排气温度2', 'IPU排气温度3',
               'IPU排气温度4', 'IPU排气温度5', 'IPU排气温度6', 'IPU排气温度'],
        '控制器': ['APU排气温度(℃)', 'APU排气温度'],
    },
    '滑油压力': {
        '台架': ['IPU滑油入口压力', '滑油系统滑油压力', 'IPU滑油出口压力'],
        '控制器': ['滑油压力(kPa)', '滑油压力'],
    },
    '滑油温度': {
        '台架': ['IPU滑油散热器进温', 'IPU滑油散热器出温', 'IPU发电机滑油温度', '滑油温度'],
        '控制器': ['滑油温度(℃)', '滑油温度'],
    },
    '滑油流量': {
        '台架': ['IPU滑油流量', '滑油系统进油流量', '滑油流量'],
        '控制器': [],
    },
    '燃油供油压力': {
        '台架': ['IPU燃油压力', '燃油离心泵出压', '燃油供油压力'],
        '控制器': ['燃油压力(kPa)', '燃油压力'],
    },
    '燃油流量': {
        '台架': ['IPU燃油流量', '燃油流量'],
        '控制器': [],
    },
    '转速': {
        '台架': ['[APSC]APU转子转速1', '[LAN]IPU转速1',
               '[APSC]APU转子转速2', '[LAN]IPU转速2'],
        '控制器': ['APU转速(%)', 'APU转速'],
    },
    '引气流量': {
        '台架': ['IPU引气质量流量', 'IPU引气流量'],
        '控制器': ['APU引气流量'],
    },
    '环控引气流量': {
        '台架': ['IPU引气质量流量', 'IPU引气流量'],
        '控制器': [],
    },
    '引气压力': {
        '台架': ['孔板压力', 'IPU引气总压', 'IPU引气压力', '环控引气压力',
               '气源压力'],
        '控制器': ['APU引气压力'],
    },
    '环控引气压力': {
        '台架': ['孔板压力', '环控引气压力', 'IPU引气总压', 'IPU引气压力'],
        '控制器': ['APU引气压力'],
    },
    '引气温度': {
        '台架': ['IPU引气总温', 'IPU引气温度', '环控引气温度', '孔板温度'],
        '控制器': ['APU引气温度'],
    },
    '环控引气温度': {
        '台架': ['孔板温度', '环控引气温度', 'IPU引气总温', 'IPU引气温度'],
        '控制器': ['APU引气温度'],
    },
    '驱动辅助发电机轴功率': {
        '台架': ['IPU发电机输入轴功率', '应辅液压泵输入轴功率'],
        '控制器': [],
    },
    '控制器输入电压': {
        '台架': ['[LAN]APSC供电电压', 'APSC供电电压'],
        '控制器': ['APSC供电电压'],
    },
    '控制器输入电流': {
        '台架': ['[LAN]APSC供电电流', 'APSC供电电流'],
        '控制器': ['功率输出用电电流监控(A)', '功率输出用电电流监控'],
    },
}


def match_channel(row, ctrl, bench):
    """在记录行备注指定的数据源（台架 / 控制器）内自动匹配通道。

    返回 ChannelMatch；匹配不到返回 None。仅在已打开的数据源内查找，
    不会跨源。
    """
    source_label = '台架' if row.is_bench else '控制器'
    src = bench if row.is_bench else ctrl
    if src is None or not src.ok:
        return None
    q = row.quantity
    hints = CHANNEL_HINTS.get(q, {}).get(source_label, [])
    candidates = []
    seen = set()
    # 1) 依据提示名（精确 → 归一化精确 → 包含）
    for rank, hint in enumerate(hints):
        hn = _channel_name_norm(hint)
        if not hn:
            continue
        exact = [ci for ci in src.channels if _channel_name_norm(ci.name) == hn]
        if exact:
            for ci in exact:
                if ci.key in seen:
                    continue
                seen.add(ci.key)
                candidates.append((100.0 - rank, ci))
            continue
        part = [ci for ci in src.channels if hn in _channel_name_norm(ci.name)]
        if part:
            ci = part[0]
            if ci.key not in seen:
                seen.add(ci.key)
                candidates.append((80.0 - rank, ci))
    # 2) 名称包含参数数量名（兜底）
    qn = _channel_name_norm(q)
    if qn:
        for ci in src.channels:
            if ci.key in seen:
                continue
            nm = _channel_name_norm(ci.name)
            if qn and qn in nm:
                seen.add(ci.key)
                candidates.append((50.0, ci))
    if not candidates:
        return None
    scored = []
    for base, ci in candidates:
        sc = base
        if any(mk in ci.name for mk in EXCLUDED_MARKERS):
            sc -= 500.0
        scored.append((sc, ci))
    scored.sort(key=lambda item: -item[0])
    # 3) 分阶段对少量候选加载数据：惩罚恒定（死）通道；数值要求吻合度加分。
    #    大 TDMS 读取单通道可能耗时约 1s，若当前最优已不可能被剩余候选超越则提前停止。
    best_score = None
    best_ci = None
    max_bonus = 120.0 if row.requirement.numeric else 0.0
    top = scored[:5]
    for idx, (sc, ci) in enumerate(top):
        if best_score is not None and best_score >= sc + max_bonus:
            break
        adj = sc
        try:
            data = src.get(ci)
        except Exception:
            data = None
        if data is not None and data.size:
            finite = data[np.isfinite(data)]
            if finite.size:
                if float(np.max(finite) - np.min(finite)) < 1e-12:
                    adj -= 60.0
                if row.requirement.numeric:
                    fit = float(np.count_nonzero(row.requirement.satisfies(data))) / float(data.size)
                    adj += fit * 120.0
        if best_score is None or adj > best_score:
            best_score = adj
            best_ci = ci
    if best_ci is None:
        return None
    return ChannelMatch(source_label, best_ci, best_score)
