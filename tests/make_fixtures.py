# -*- coding: utf-8 -*-
"""生成 tests/fixtures/ 下的测试样本文件。

用法（推荐在 SignalScapePy38 虚拟环境中运行）::

    python tests/make_fixtures.py            # 生成 tdms（需 nptdms）+ xlsx（需 openpyxl）
    python tests/make_fixtures.py --xlsx-only  # 只生成 xlsx

虚拟环境未安装 openpyxl 时，可用基础解释器单独生成 xlsx::

    <base python> tests/make_fixtures.py --xlsx-only
"""
import os
import sys

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
N_POINTS = 1000


def _ensure_dir():
    if not os.path.isdir(FIXTURE_DIR):
        os.makedirs(FIXTURE_DIR)


def make_tdms():
    """生成 sample.tdms：1 个组 + 4 个通道（其中 2 个应被默认过滤规则排除）"""
    from nptdms import TdmsWriter, RootObject, GroupObject, ChannelObject

    path = os.path.join(FIXTURE_DIR, 'sample.tdms')
    if os.path.exists(path):
        os.remove(path)

    t = [i * 0.02 for i in range(N_POINTS)]
    import math
    temp = [50.0 + 10.0 * math.sin(i / 50.0) for i in range(N_POINTS)]
    press = [100.0 + 5.0 * math.cos(i / 30.0) for i in range(N_POINTS)]
    status = [0] * N_POINTS
    fault = [1.0] * N_POINTS

    with TdmsWriter(path) as writer:
        writer.write_segment([
            RootObject(properties={'name': 'sample'}),
            GroupObject('试验组'),
            ChannelObject('试验组', '温度', temp),
            ChannelObject('试验组', '压力', press),
            ChannelObject('试验组', '转速_status', status),
            ChannelObject('试验组', '故障标志', fault),
        ])
    print('written', path)
    return path


def make_xlsx():
    """生成 sample.xlsx（常规时刻）与 midnight.xlsx（跨零点时刻）"""
    try:
        from openpyxl import Workbook
    except ImportError:
        print('skip xlsx: openpyxl not available in this interpreter')
        return None

    # 约定：第1行日期；第3行变量编号；第4行变量名称；第5行单位；第6行起数据
    def build(path, times, values, names):
        wb = Workbook()
        ws = wb.active
        ws.cell(row=1, column=1, value='2024-05-01')
        for c, nm in enumerate(names, start=2):
            ws.cell(row=3, column=c, value='P%d' % c)
            ws.cell(row=4, column=c, value=nm)
            ws.cell(row=5, column=c, value='-')
        for r, (t, vals) in enumerate(zip(times, values), start=6):
            ws.cell(row=r, column=1, value=t)
            for c, v in enumerate(vals, start=2):
                if v is None:
                    continue  # 空单元格 → 测试 NaN 处理
                ws.cell(row=r, column=c, value=v)
        wb.save(path)
        print('written', path)

    n = 50
    times = ['%02d:%02d:%02d' % (0, 0, i) for i in range(n)]
    values = []
    for i in range(n):
        row = [10.0 + i, 20.0 + 2 * i, 1]
        if i == 10:  # 制造一个空单元格
            row[1] = None
        values.append(row)
    build(os.path.join(FIXTURE_DIR, 'sample.xlsx'), times, values,
          ['温度', '压力', '状态_status'])

    # 跨零点：23:59:58 → 00:00:03
    times2 = ['23:59:58', '23:59:59', '00:00:00', '00:00:01', '00:00:02', '00:00:03']
    values2 = [[float(i), 100.0 + i] for i in range(len(times2))]
    build(os.path.join(FIXTURE_DIR, 'midnight.xlsx'), times2, values2,
          ['温度', '压力'])
    return os.path.join(FIXTURE_DIR, 'sample.xlsx')


def make_autorecord_tdms():
    """生成性能数据自动录取用的小样本：控制器(2000点/20ms) + 台架(1000点/40ms)"""
    from nptdms import TdmsWriter, RootObject, GroupObject, ChannelObject

    n_c = 2000
    n_b = 1000
    total = 40.0
    tc = [i * total / n_c for i in range(n_c)]
    tb = [i * total / n_b for i in range(n_b)]

    def _ramp(t, t0, t1, v0, v1):
        return v0 + (v1 - v0) * min(max((t - t0) / (t1 - t0), 0.0), 1.0)

    rpm = []
    for t in tc:
        if t < 2.0:
            v = 0.0
        elif t < 3.0:
            v = _ramp(t, 2.0, 3.0, 0.0, 55.0)
        elif t < 5.0:
            v = _ramp(t, 3.0, 5.0, 55.0, 98.0)
        elif t < 5.5:
            v = _ramp(t, 5.0, 5.5, 98.0, 100.0)
        elif t < 30.0:
            v = 100.0
        elif t < 33.0:
            v = _ramp(t, 30.0, 33.0, 100.0, 0.0)
        else:
            v = 0.0
        rpm.append(v)
    start_cmd = [1.0 if 2.0 <= t < 5.0 else 0.0 for t in tc]
    eg_pts = []
    vib = []
    for t in tc:
        if t < 2.0:
            eg = 80.0
        elif t < 15.0:
            eg = 500.0 + 100.0 * (t - 2.0) / 13.0
        elif t < 30.0:
            eg = 600.0
        else:
            eg = 600.0 - 500.0 * min(max((t - 30.0) / 3.0, 0.0), 1.0)
        eg_pts.append(eg)
        vib.append(4.0 if 2.0 <= t < 30.0 else 0.5)
    ctrl_path = os.path.join(FIXTURE_DIR, 'ctrl_sample.tdms')
    if os.path.exists(ctrl_path):
        os.remove(ctrl_path)
    with TdmsWriter(ctrl_path) as w:
        w.write_segment([
            RootObject(properties={'name': 'ctrl_sample'}),
            GroupObject('RIU4B接收'),
            ChannelObject('RIU4B接收', 'APU转速(%)', rpm),
            ChannelObject('RIU4B接收', 'APU起动中', start_cmd),
            ChannelObject('RIU4B接收', 'APU排气温度(℃)', eg_pts),
            ChannelObject('RIU4B接收', 'IPU振动(g)', vib),
            ChannelObject('RIU4B接收', '滑油温度(℃)', [60.0 + 0.01 * i for i in range(n_c)]),
            ChannelObject('RIU4B接收', '燃油压力(kPa)', [300.0 + 0.001 * i for i in range(n_c)]),
            ChannelObject('RIU4B接收', 'APSC供电电压', [28.0] * n_c),
            ChannelObject('RIU4B接收', '功率输出用电电流监控(A)', [5.0] * n_c),
        ])

    flow = [2000.0 if 10.0 <= t < 26.0 else 1000.0 for t in tb]
    power = [40.0 if 12.0 <= t < 20.0 else 20.0 for t in tb]
    orif = [420.0 if 8.0 <= t < 22.0 else 350.0 for t in tb]
    volt = []
    curr = []
    for t in tb:
        if 2.0 <= t < 5.0:
            volt.append(24.0 if t < 4.0 else 26.0)
            curr.append(200.0 * min((t - 2.0) / 1.0, (5.0 - t) / 2.0))
        else:
            volt.append(28.0)
            curr.append(0.0)
    bench_path = os.path.join(FIXTURE_DIR, 'bench_sample.tdms')
    if os.path.exists(bench_path):
        os.remove(bench_path)
    with TdmsWriter(bench_path) as w:
        w.write_segment([
            RootObject(properties={'name': 'bench_sample'}),
            GroupObject('AI_data'),
            ChannelObject('AI_data', '环境压力', [100.0] * n_b),
            ChannelObject('AI_data', '环境温度', [20.0] * n_b),
            ChannelObject('AI_data', 'IPU进气总温1', [25.0] * n_b),
            ChannelObject('AI_data', 'IPU滑油入口压力', [550.0] * n_b),
            ChannelObject('AI_data', 'IPU滑油散热器进温', [70.0] * n_b),
            ChannelObject('AI_data', 'IPU滑油流量', [30.0] * n_b),
            ChannelObject('AI_data', 'IPU燃油压力', [300.0] * n_b),
            ChannelObject('AI_data', 'IPU燃油流量', [200.0] * n_b),
            ChannelObject('AI_data', 'IPU发电机负载电压', volt),
            ChannelObject('AI_data', 'IPU发电机负载电流', curr),
            ChannelObject('AI_data', '孔板压力', orif),
            ChannelObject('AI_data', '孔板温度', [150.0] * n_b),
            ChannelObject('AI_data', 'IPU引气总压', [400.0] * n_b),
            ChannelObject('AI_data', 'IPU引气温度', [180.0] * n_b),
            ChannelObject('AI_data', 'IPU排气温度1', [550.0] * n_b),
            GroupObject('Other_Data'),
            ChannelObject('Other_Data', 'IPU引气质量流量', flow),
            ChannelObject('Other_Data', 'IPU发电机输入轴功率', power),
            ChannelObject('Other_Data', '应辅液压泵输入轴功率', [5.0] * n_b),
            ChannelObject('Other_Data', '[LAN]IPU转速1', rpm[::2]),
            ChannelObject('Other_Data', '[LAN]APSC供电电压', [0.0] * n_b),
            ChannelObject('Other_Data', '[LAN]APSC供电电流', [4.0] * n_b),
        ])
    print('written', ctrl_path)
    print('written', bench_path)
    return ctrl_path, bench_path


# 记录表规格：(kind, ...)；data 行 = (seq, name, [(sub, unit, req, remark), ...])
_TABLE_SPECS = [
    ('附表 8 地面起动发动机模式试验记录表', [
        ('data', 1, '环境压力 Pamb', [('', 'kPa', '实测', '台架')]),
        ('data', 2, '环境温度 T0', [('', '℃', '实测', '台架')]),
        ('section', '起动阶段（序 3~7）'),
        ('data', 3, '起动电压（起动电流最大时）', [('', 'V', '20～30', '台架')]),
        ('data', 4, '起动电流最大值', [('', 'A', '≤270', '台架')]),
        ('data', 5, '起动时间', [('', 's', '≤30', '')]),
        ('data', 6, '振动最大值', [('', 'g', '≤10', '')]),
        ('data', 7, '排气温度最大值', [('', '℃', '实测', '')]),
        ('section', '起动发动机阶段（序 8~23）'),
        ('data', 8, '进气温度 T1', [('', '℃', '实测', '台架')]),
        ('data', 9, '滑油压力（绝压）', [('', 'kPa', '510～580', '台架')]),
        ('data', 10, '滑油温度', [('', '℃', '≤120', '')]),
        ('data', 11, '滑油流量', [('', 'L/min', '≥25', '台架')]),
        ('data', 12, '燃油供油压力', [('', 'kPa', '300±30', '')]),
        ('data', 13, '燃油流量（最大）', [('', 'kg/h', '≤235', '台架')]),
        ('data', 14, '转速', [('稳态', '%', '102±1.7', ''),
                            ('载荷变动时', '%', '100±6.2', '')]),
        ('data', 15, '引气流量', [('（实测值）QECS 实测', 'kg/s', '注 5）', '台架'),
                              ('（修正值）QECS 修正', 'kg/s', '≥1.39', '台架')]),
        ('data', 16, '引气压力', [('（实测值）PECS 实测', 'kPa', '注 3）', '台架'),
                              ('（修正值）PECS 修正', 'kPa', '≥394', '台架')]),
        ('data', 17, '引气温度', [('（实测值）TECS 实测', '℃', '注 7）', '台架'),
                              ('（修正值）TECS 修正', '℃', '≤234', '台架')]),
        ('data', 18, '排气温度（最大）', [('（实测值）TEGT 实测', '℃', '注 9）', ''),
                                     ('（修正值）TEGT 修正', '℃', '≤699', '')]),
        ('data', 19, '驱动辅助发电机轴功率', [('', 'kW', '≥27', '台架')]),
        ('data', 20, '振动值（稳态）', [('', 'g', '≤10', '')]),
        ('data', 21, '稳态工作时控制器输入电压', [('', 'V', '20～30', '台架')]),
        ('data', 22, '稳态工作时控制器输入电流', [('', 'A', '≤90', '')]),
        ('data', 23, '余转时间', [('', 's', '≥45', '')]),
    ]),
    ('附表 9 地面提供辅助功率模式试验记录表', [
        ('data', 1, '环境压力 Pamb', [('', 'kPa', '实测', '台架')]),
        ('data', 2, '环境温度 T0', [('', '℃', '实测', '台架')]),
        ('section', '起动阶段（序 3~7）'),
        ('data', 3, '起动电压（起动电流最大时）', [('', 'V', '20～30', '台架')]),
        ('data', 4, '起动电流最大值', [('', 'A', '≤270', '台架')]),
        ('data', 5, '起动时间', [('', 's', '≤30', '')]),
        ('data', 6, '振动最大值', [('', 'g', '≤10', '')]),
        ('data', 7, '排气温度（最大）', [('', '℃', '实测', '')]),
        ('section', '提供辅助功率阶段（序 8~22）'),
        ('data', 8, '进气温度 T1', [('', '℃', '实测', '台架')]),
        ('data', 9, '滑油压力（绝压）', [('', 'kPa', '510～580', '台架')]),
        ('data', 10, '滑油温度', [('', '℃', '≤120', '')]),
        ('data', 11, '滑油流量', [('', 'L/min', '≥25', '台架')]),
        ('data', 12, '燃油供油压力', [('', 'kPa', '300±30', '')]),
        ('data', 13, '燃油流量（最大）', [('', 'kg/h', '≤200', '台架')]),
        ('data', 14, '转速', [('稳态', '%', '100±1.7', ''),
                            ('载荷变动时', '%', '100±6.2', '')]),
        ('data', 15, '环控引气流量', [('', 'kg/h', '≥1700', '台架')]),
        ('data', 16, '环控引气压力', [('（实测值）PECS 实测', 'kPa', '注 3）', '台架'),
                                 ('（修正值）PECS 修正', 'kPa', '≥400', '台架')]),
        ('data', 17, '环控引气温度', [('（实测值）TECS 实测', '℃', '注 5）', '台架'),
                                 ('（修正值）TECS 修正', '℃', '≤225', '台架')]),
        ('data', 18, '驱动辅助发电机轴功率（最大）', [('', 'kW', '≥35', '台架')]),
        ('data', 19, '排气温度（最大）', [('', '℃', '实测', '')]),
        ('data', 20, '振动值（稳态）', [('', 'g', '≤10', '')]),
        ('data', 21, '稳态工作时控制器输入电压', [('', 'V', '20～30', '台架')]),
        ('data', 22, '稳态工作时控制器输入电流', [('', 'A', '≤90', '台架')]),
        ('data', 23, '余转时间', [('', 's', '≥45', '')]),
    ]),
    ('附表 10 模拟空中提供应急功率模式试验记录表', [
        ('data', 1, '环境压力 Pamb', [('', 'kPa', '实测', '台架')]),
        ('data', 2, '环境温度 T0', [('', '℃', '实测', '台架')]),
        ('section', '起动阶段（序 3~7）'),
        ('data', 3, '起动电压最大值', [('', 'V', '28±2', '台架')]),
        ('data', 4, '起动电流最大值', [('', 'A', '≤270', '台架')]),
        ('data', 5, '起动时间', [('', 's', '≤30', '')]),
        ('data', 6, '自加速时间', [('', 's', '≤15', '')]),
        ('data', 7, '振动最大值', [('', 'g', '≤10', '')]),
        ('section', '提供应急功率阶段（序 8~20）'),
        ('data', 8, '进气温度 T1', [('', '℃', '实测', '台架')]),
        ('data', 9, '滑油压力（绝压）', [('', 'kPa', '510～580', '台架')]),
        ('data', 10, '滑油温度', [('', '℃', '≤120', '')]),
        ('data', 11, '滑油流量', [('', 'L/min', '≥25', '台架')]),
        ('data', 12, '燃油供油压力', [('', 'kPa', '300±30', '')]),
        ('data', 13, '燃油流量（最大）', [('', 'kg/h', '≤200', '台架')]),
        ('data', 14, '转速', [('稳态', '%', '100±1.7', ''),
                            ('载荷变动时', '%', '100±6.2', '')]),
        ('data', 15, '驱动辅助发电机轴功率（最大）', [('', 'kW', '≥35', '台架')]),
        ('data', 16, '排气温度（最大）', [('', '℃', '实测', '')]),
        ('data', 17, '振动值（稳态）', [('', 'g', '≤10', '')]),
        ('data', 18, '控制器输入电流', [('', 'A', '≤50', '台架')]),
        ('note', '注：1）起动时间：从永磁同步电动机接通电源至转子加速至 98%的时间。'),
        ('note', '2）自加速时间：转子转速从 55%加速至 98%的时间。'),
    ]),
    ('附表 11 模拟空中辅助起动发动机模式试验记录表', [
        ('data', 1, '环境压力 Pamb', [('', 'kPa', '实测', '台架')]),
        ('data', 2, '环境温度 T0', [('', '℃', '实测', '台架')]),
        ('section', '起动阶段（序 3~7）'),
        ('data', 3, '起动电压最大值', [('', 'V', '28±2', '台架')]),
        ('data', 4, '起动电流最大值', [('', 'A', '≤270', '台架')]),
        ('data', 5, '起动时间', [('', 's', '≤30', '')]),
        ('data', 6, '自加速时间', [('', 's', '≤15', '')]),
        ('data', 7, '振动最大值', [('', 'g', '≤10', '')]),
        ('section', '起动发动机阶段（序 8~22）'),
        ('data', 8, '进气温度 T1', [('', '℃', '实测', '台架')]),
        ('data', 9, '滑油压力（绝压）', [('', 'kPa', '510～580', '台架')]),
        ('data', 10, '滑油温度', [('', '℃', '≤120', '')]),
        ('data', 11, '滑油流量', [('', 'L/min', '≥25', '台架')]),
        ('data', 12, '燃油供油压力', [('', 'kPa', '300±30', '')]),
        ('data', 13, '燃油流量（最大）', [('', 'kg/h', '≤235', '台架')]),
        ('data', 14, '转速', [('稳态', '%', '102±1.7', ''),
                            ('载荷变动时', '%', '100±6.2', '')]),
        ('data', 15, '引气流量', [('', 'kg/s', '实测', '台架')]),
        ('data', 16, '引气压力', [('', 'kPa', '实测', '台架')]),
        ('data', 17, '引气温度', [('', '℃', '实测', '台架')]),
        ('data', 18, '排气温度（最大）', [('', '℃', '实测', '')]),
        ('data', 19, '驱动辅助发电机轴功率', [('', 'kW', '≥16.5', '台架')]),
        ('data', 20, '振动值（稳态）', [('', 'g', '≤10', '')]),
        ('data', 21, '控制器输入电流', [('', 'A', '≤80', '台架')]),
        ('data', 22, '余转时间', [('', 's', '≥45', '')]),
    ]),
]


def _build_record_table(doc, title, spec):
    doc.add_paragraph(title)
    # 统计表格行数
    n_rows = 1
    for item in spec:
        n_rows += (len(item[2]) if item[0] == 'data' else 1)
    tbl = doc.add_table(rows=n_rows, cols=7)
    try:
        tbl.style = 'Table Grid'
    except Exception:
        pass
    # 表头（测试参数跨两列；只写首列避免合并后文本重复）
    header = ['序号', '测试参数', '', '单位', '要求值', '试验值', '备注']
    for i, v in enumerate(header):
        if v:
            tbl.cell(0, i).text = v
    hdr = tbl.rows[0]
    hdr.cells[1].merge(hdr.cells[2])
    r_i = 1
    for item in spec:
        kind = item[0]
        if kind == 'section':
            cell = tbl.cell(r_i, 0).merge(tbl.cell(r_i, 6))
            cell.text = item[1]
            r_i += 1
        elif kind == 'note':
            cell = tbl.cell(r_i, 0).merge(tbl.cell(r_i, 6))
            cell.text = item[1]
            r_i += 1
        else:
            _seq, name, subs = item[1], item[2], item[3]
            sub_start = r_i
            remarks = [s[3] for s in subs]
            merge_remark = (len(subs) > 1 and len(set(remarks)) == 1
                            and bool(remarks[0]))
            # 纵向合并的单元格只写首行一次，避免合并后文本重复
            tbl.cell(sub_start, 0).text = str(_seq)
            tbl.cell(sub_start, 1).text = name
            for j, (sub, unit, req, remark) in enumerate(subs):
                rr = r_i + j
                tbl.cell(rr, 2).text = sub or ''
                tbl.cell(rr, 3).text = unit
                tbl.cell(rr, 4).text = req
                tbl.cell(rr, 5).text = ''
                if merge_remark:
                    if j == 0:
                        tbl.cell(rr, 6).text = remark
                else:
                    tbl.cell(rr, 6).text = remark or ''
            if len(subs) > 1:
                tbl.cell(sub_start, 0).merge(tbl.cell(sub_start + len(subs) - 1, 0))
                tbl.cell(sub_start, 1).merge(tbl.cell(sub_start + len(subs) - 1, 1))
                if merge_remark:
                    tbl.cell(sub_start, 6).merge(
                        tbl.cell(sub_start + len(subs) - 1, 6))
            else:
                if not subs[0][0]:
                    tbl.cell(sub_start, 1).merge(tbl.cell(sub_start, 2))
            r_i += len(subs)


def make_record_docx():
    """生成附表 8~11 四种工作模式的试验记录表 docx 样本"""
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        print('skip record_tables.docx: python-docx not available in this interpreter')
        return None
    doc = Document()
    style = doc.styles['Normal']
    style.font.name = 'SimSun'
    style.font.size = Pt(10.5)
    for title, spec in _TABLE_SPECS:
        _build_record_table(doc, title, spec)
        doc.add_paragraph('')
    path = os.path.join(FIXTURE_DIR, 'record_tables.docx')
    doc.save(path)
    print('written', path)
    return path


if __name__ == '__main__':
    _ensure_dir()
    if '--autorecord-only' in sys.argv:
        make_autorecord_tdms()
        make_record_docx()
    else:
        if '--xlsx-only' not in sys.argv:
            make_tdms()
        make_xlsx()
        if '--xlsx-only' not in sys.argv:
            make_autorecord_tdms()
            make_record_docx()
