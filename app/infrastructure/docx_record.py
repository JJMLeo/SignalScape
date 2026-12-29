# -*- coding: utf-8 -*-
"""试验记录表 docx 读写适配：解析工作模式记录表、回填“试验值”列。"""
import re
from collections import OrderedDict

from app.domain.auto_record.models import DEFAULT_COLS, RecordRow, RecordTable
from app.domain.auto_record.naming import _SPACE_RE

_HEADER_KEYS = OrderedDict([
    ('序号', 'seq'),
    ('测试参数', 'name'),
    ('单位', 'unit'),
    ('要求值', 'req'),
    ('试验值', 'value'),
    ('备注', 'remark'),
])


def parse_record_docx(path):
    """解析试验记录表格 docx，返回 [RecordTable, ...]（按文档中表格顺序）"""
    from docx import Document
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph

    doc = Document(path)
    tables = []
    last_title = ''
    raw_index = -1
    for child in doc.element.body.iterchildren():
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            p = Paragraph(child, doc)
            txt = (p.text or '').strip()
            if txt:
                last_title = txt
        elif tag == 'tbl':
            raw_index += 1
            tbl = DocxTable(child, doc)
            table = _parse_docx_table(tbl, last_title, len(tables), raw_index)
            if table is not None and table.rows:
                tables.append(table)
    return tables


def _collapse_ws(text):
    return _SPACE_RE.sub(' ', (text or '')).strip()


def _detect_columns(tbl):
    """由表头行推断各列网格下标（兼容 6 列 / 含子项的 7 列表格）"""
    for row in list(tbl.rows)[:3]:
        cells = [_collapse_ws(c.text) for c in row.cells]
        found = {}
        for i, txt in enumerate(cells):
            key = _HEADER_KEYS.get(txt.replace(' ', ''))
            if key and key not in found:
                found[key] = i
        if len(found) == len(_HEADER_KEYS):
            cols = dict(DEFAULT_COLS)
            cols.update(found)
            # 测试参数与单位之间存在未命名的子项列
            if cols['unit'] - cols['name'] >= 2:
                cols['sub'] = cols['name'] + 1
            else:
                cols['sub'] = None
            return cols
    return dict(DEFAULT_COLS)


def _parse_docx_table(tbl, title, index, doc_index=None):
    rows = []
    notes = []
    section = ''
    cols = _detect_columns(tbl)
    c_seq = cols['seq']
    c_name = cols['name']
    c_sub = cols.get('sub')
    c_unit = cols['unit']
    c_req = cols['req']
    c_remark = cols['remark']
    need_cols = max(c_seq, c_name, c_unit, c_req, c_remark,
                    c_sub if c_sub is not None else 0) + 1
    for r_i, row in enumerate(tbl.rows):
        cells = [_collapse_ws((c.text or '')) for c in row.cells]
        # 补齐列数
        while len(cells) < need_cols:
            cells.append('')
        seq_txt = cells[c_seq]
        # 表头
        if seq_txt == '序号' or ('序号' in seq_txt and '测试参数' in ' '.join(cells)):
            continue
        uniq = list(OrderedDict.fromkeys([c for c in cells if c]))
        if not uniq:
            continue
        # 整行合并：备注 / 附注 / 页脚
        if len(uniq) == 1:
            txt = uniq[0]
            if '阶段' in txt:
                section = txt
            else:
                notes.append(txt)
            continue
        # 数据行：序号须为数字
        if not re.fullmatch(r'\d+', seq_txt or ''):
            joined = ' '.join(uniq)
            if '阶段' in joined:
                section = joined
            elif joined:
                notes.append(joined)
            continue
        seq = int(seq_txt)
        name = cells[c_name]
        if c_sub is not None and c_sub != c_name:
            sub_val = cells[c_sub]
            sub = sub_val if (sub_val and sub_val != name) else ''
        else:
            sub = ''
        unit = cells[c_unit]
        req = cells[c_req]
        remark = cells[c_remark]
        rows.append(RecordRow(index, r_i, seq, name, sub, unit, req, remark, section))
    if not rows:
        return None
    return RecordTable(index, title, rows, notes, doc_index=doc_index, cols=cols)


def _set_cell_text(cell, text):
    """写入单元格文本，尽量保留原段落格式"""
    paragraphs = cell.paragraphs
    if not paragraphs:
        cell.add_paragraph(text)
        return
    p = paragraphs[0]
    runs = p.runs
    if runs:
        runs[0].text = text
        for r in runs[1:]:
            r._element.getparent().remove(r._element)
    else:
        p.add_run(text)
    for extra in paragraphs[1:]:
        extra._element.getparent().remove(extra._element)


def fill_record_docx(template_path, table, values_by_row, output_path):
    """复制模板并把 {row_idx: 文本} 写入对应表格的“试验值”列。

    table 可为 RecordTable（使用其文档内真实表格下标与试验值列映射），
    也可为整数（直接作为 doc.tables 下标，试验值列默认第 6 列）。
    """
    from docx import Document

    if isinstance(table, RecordTable):
        table_index = table.doc_index
        value_col = table.value_col
    else:
        table_index = int(table)
        value_col = 5
    doc = Document(template_path)
    if table_index < 0 or table_index >= len(doc.tables):
        raise ValueError('表格序号无效: %s' % table_index)
    tbl = doc.tables[table_index]
    for row_idx, text in (values_by_row or {}).items():
        if text is None or text == '':
            continue
        if row_idx < 0 or row_idx >= len(tbl.rows):
            continue
        row = tbl.rows[row_idx]
        if len(row.cells) <= value_col:
            continue
        _set_cell_text(row.cells[value_col], str(text))
    doc.save(output_path)
