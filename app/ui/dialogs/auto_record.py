# -*- coding: utf-8 -*-
"""表示层对话框：性能数据自动录取界面。

交互流程：
1. 选择控制器 TDMS、台架 TDMS、试验记录表 docx；
2. 选择工作模式（默认按文件名自动识别）；
3. 点击“开始计算”后台线程执行 AutoRecordService.run_auto_record；
4. 在表格中查看/手动修正通道映射与要求值（修改后自动复用已打开的数据源重算）；
5. 回填并另存记录表 docx、保存带截取时段的曲线图。
"""
import os
import threading

from PySide2.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QCheckBox, QDoubleSpinBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QSplitter, QTextEdit, QWidget, QFileDialog,
    QAbstractItemView, QGroupBox, QSizePolicy,
)
from PySide2.QtCore import Qt, QObject, Signal, Slot
from PySide2.QtGui import QColor

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from app.services.auto_record_service import AutoRecordOutcome, AutoRecordService

COL_SEQ = 0
COL_NAME = 1
COL_SUB = 2
COL_UNIT = 3
COL_REQ = 4
COL_SOURCE = 5
COL_CHANNEL = 6
COL_VALUE = 7

_HEADERS = ['序号', '测试参数', '子项', '单位', '要求值', '备注/数据源', '匹配通道', '试验值']
_COL_WIDTHS = [44, 150, 120, 52, 88, 86, 200, 80]

_ACTIVE_BRIDGES = set()


class _RecordBridge(QObject):
    done = Signal(object)


def _record_worker(bridge, kwargs, service=None):
    outcome = None
    try:
        outcome = (service or AutoRecordService()).run_auto_record(**kwargs)
    except Exception as e:  # run_auto_record 自身不抛异常，此处兜底
        outcome = AutoRecordOutcome()
        outcome.error = '%s: %s' % (type(e).__name__, e)
    if getattr(bridge, 'owner_closed', False):
        try:
            outcome.close()
        except Exception:
            pass
    try:
        bridge.done.emit(outcome)
    finally:
        _ACTIVE_BRIDGES.discard(bridge)


class AutoRecordDialog(QDialog):
    """性能数据自动录取对话框"""

    def __init__(self, parent=None, ctrl_path='', bench_path='', docx_path=''):
        super().__init__(parent)
        self.setWindowTitle('性能数据自动录取')
        self.resize(1280, 800)

        self._service = AutoRecordService()
        self._ctrl_path = ''
        self._bench_path = ''
        self._docx_path = ''
        self._mode_tables = []
        self._outcome = None
        self._channel_overrides = {}
        self._requirement_overrides = {}
        self._busy = False
        self._pending_run = False
        self._closing = False
        self._bridge = None
        self._updating_mode = False
        self._updating_table = False
        self._table_key = None
        self._widget_table = None
        self._row_widgets = {}

        self._build_ui()

        if ctrl_path:
            self.set_path('ctrl', ctrl_path)
        if bench_path:
            self.set_path('bench', bench_path)
        if docx_path:
            self.set_path('docx', docx_path)

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # --- 文件与参数区 ---
        top = QGroupBox('数据源与录取设置')
        grid = QGridLayout(top)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.ed_ctrl = QLineEdit()
        self.ed_ctrl.setReadOnly(True)
        self.ed_ctrl.setPlaceholderText('控制器 TDMS 数据文件…')
        self.btn_ctrl = QPushButton('浏览…')
        self.btn_ctrl.clicked.connect(lambda *_: self._on_pick_file('ctrl'))

        self.ed_bench = QLineEdit()
        self.ed_bench.setReadOnly(True)
        self.ed_bench.setPlaceholderText('台架 TDMS 数据文件…')
        self.btn_bench = QPushButton('浏览…')
        self.btn_bench.clicked.connect(lambda *_: self._on_pick_file('bench'))

        self.ed_docx = QLineEdit()
        self.ed_docx.setReadOnly(True)
        self.ed_docx.setPlaceholderText('试验记录表 docx（附表 8~11）…')
        self.btn_docx = QPushButton('浏览…')
        self.btn_docx.clicked.connect(lambda *_: self._on_pick_file('docx'))

        self.cb_mode = QComboBox()
        self.cb_mode.setMinimumWidth(320)
        self.cb_mode.addItem('自动识别（按文件名）', None)
        self.cb_mode.currentIndexChanged.connect(self._on_mode_changed)

        self.chk_auto = QCheckBox('自动估算采样间隔')
        self.chk_auto.setChecked(True)
        self.chk_auto.toggled.connect(self._on_auto_interval_toggled)
        self.sb_ctrl = QDoubleSpinBox()
        self.sb_ctrl.setRange(0.01, 100000.0)
        self.sb_ctrl.setDecimals(2)
        self.sb_ctrl.setValue(20.0)
        self.sb_ctrl.setSuffix(' ms')
        self.sb_ctrl.setEnabled(False)
        self.sb_bench = QDoubleSpinBox()
        self.sb_bench.setRange(0.01, 100000.0)
        self.sb_bench.setDecimals(2)
        self.sb_bench.setValue(20.0)
        self.sb_bench.setSuffix(' ms')
        self.sb_bench.setEnabled(False)

        grid.addWidget(QLabel('控制器数据:'), 0, 0)
        grid.addWidget(self.ed_ctrl, 0, 1, 1, 4)
        grid.addWidget(self.btn_ctrl, 0, 5)
        grid.addWidget(QLabel('台架数据:'), 1, 0)
        grid.addWidget(self.ed_bench, 1, 1, 1, 4)
        grid.addWidget(self.btn_bench, 1, 5)
        grid.addWidget(QLabel('记录表格:'), 2, 0)
        grid.addWidget(self.ed_docx, 2, 1, 1, 4)
        grid.addWidget(self.btn_docx, 2, 5)
        grid.addWidget(QLabel('工作模式:'), 3, 0)
        grid.addWidget(self.cb_mode, 3, 1, 1, 2)
        lbl_mode_tip = QLabel('记录表解析自 docx；默认按 TDMS 文件名关键词自动匹配')
        lbl_mode_tip.setStyleSheet('color:#7f8c9a; font-size:11px;')
        grid.addWidget(lbl_mode_tip, 3, 3, 1, 3)

        interval_box = QWidget()
        ilay = QHBoxLayout(interval_box)
        ilay.setContentsMargins(0, 0, 0, 0)
        ilay.setSpacing(6)
        ilay.addWidget(self.chk_auto)
        ilay.addWidget(QLabel('控制器'))
        ilay.addWidget(self.sb_ctrl)
        ilay.addSpacing(10)
        ilay.addWidget(QLabel('台架'))
        ilay.addWidget(self.sb_bench)
        ilay.addStretch(1)
        grid.addWidget(QLabel('采样间隔:'), 4, 0)
        grid.addWidget(interval_box, 4, 1, 1, 5)
        grid.setColumnStretch(1, 1)

        self._inputs = [
            self.ed_ctrl, self.btn_ctrl, self.ed_bench, self.btn_bench,
            self.ed_docx, self.btn_docx, self.cb_mode, self.chk_auto,
            self.sb_ctrl, self.sb_bench,
        ]
        root.addWidget(top)

        # --- 结果区：左表格 / 右摘要+曲线 ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(6)
        self.table = QTableWidget(0, len(_HEADERS))
        self.table.setHorizontalHeaderLabels(_HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked |
                                   QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.SelectedClicked)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(False)
        for i, w in enumerate(_COL_WIDTHS):
            self.table.setColumnWidth(i, w)
        header.setSectionResizeMode(COL_CHANNEL, QHeaderView.Stretch)
        self.table.itemChanged.connect(self._on_item_changed)
        left_lay.addWidget(self.table, 1)

        self.txt_warnings = QTextEdit()
        self.txt_warnings.setReadOnly(True)
        self.txt_warnings.setMaximumHeight(84)
        self.txt_warnings.setPlaceholderText('告警与说明信息…')
        left_lay.addWidget(self.txt_warnings)

        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(6)
        self.lbl_table = QLabel('记录表: -')
        self.lbl_table.setWordWrap(True)
        self.lbl_window = QLabel('载荷满足时段: -')
        self.lbl_window.setWordWrap(True)
        self.lbl_interval = QLabel('采样间隔: -')
        self.lbl_interval.setStyleSheet('color:#4a5568;')
        for lb in (self.lbl_table, self.lbl_window, self.lbl_interval):
            right_lay.addWidget(lb)
        self._figure = Figure(figsize=(5.0, 4.0), dpi=100)
        self._canvas = FigureCanvas(self._figure)
        self._canvas.setMinimumWidth(360)
        self._canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        right_lay.addWidget(self._canvas, 1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([760, 480])
        root.addWidget(splitter, 1)

        # --- 底部状态与操作按钮 ---
        self.lbl_status = QLabel('请选择数据文件与试验记录表')
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet('color:#4a5568;')
        self.btn_start = QPushButton('开始计算')
        self.btn_start.clicked.connect(lambda *_: self._request_run())
        self.btn_fill = QPushButton('回填并另存 docx…')
        self.btn_fill.clicked.connect(lambda *_: self._on_fill_clicked())
        self.btn_fill.setEnabled(False)
        self.btn_plot = QPushButton('保存曲线图…')
        self.btn_plot.clicked.connect(lambda *_: self._on_plot_clicked())
        self.btn_plot.setEnabled(False)
        self.btn_close = QPushButton('关闭')
        self.btn_close.clicked.connect(lambda *_: self.close())

        bar = QHBoxLayout()
        bar.addWidget(self.lbl_status, 1)
        bar.addWidget(self.btn_start)
        bar.addWidget(self.btn_fill)
        bar.addWidget(self.btn_plot)
        bar.addWidget(self.btn_close)
        root.addLayout(bar)

        self._draw_plot(None, None, '')
        self._update_buttons()

    # ------------------------------------------------------------------
    # 文件与模式选择
    # ------------------------------------------------------------------
    def _on_pick_file(self, kind):
        if kind == 'docx':
            title = '选择试验记录表 docx'
            flt = 'Word 文档 (*.docx);;所有文件 (*.*)'
            cur = self._docx_path
        elif kind == 'ctrl':
            title = '选择控制器 TDMS 数据文件'
            flt = 'TDMS 数据文件 (*.tdms);;所有文件 (*.*)'
            cur = self._ctrl_path
        else:
            title = '选择台架 TDMS 数据文件'
            flt = 'TDMS 数据文件 (*.tdms);;所有文件 (*.*)'
            cur = self._bench_path
        start_dir = os.path.dirname(cur) if cur else ''
        path, _ = QFileDialog.getOpenFileName(self, title, start_dir, flt)
        if path:
            self.set_path(kind, path)

    def set_path(self, kind, path):
        """设置文件路径（界面与测试共用，不弹文件对话框）"""
        path = os.path.abspath(path) if path else ''
        if kind == 'ctrl':
            self._ctrl_path = path
            self.ed_ctrl.setText(path)
            self._channel_overrides.clear()
        elif kind == 'bench':
            self._bench_path = path
            self.ed_bench.setText(path)
            self._channel_overrides.clear()
        elif kind == 'docx':
            self._docx_path = path
            self.ed_docx.setText(path)
            self._channel_overrides.clear()
            self._requirement_overrides.clear()
            self._populate_modes(path)
        self._reset_results()
        self._set_status('已选择 %s，点击【开始计算】' % (os.path.basename(path) or '-'))

    def _populate_modes(self, docx_path):
        self._mode_tables = []
        self._updating_mode = True
        try:
            self.cb_mode.clear()
            self.cb_mode.addItem('自动识别（按文件名）', None)
            if docx_path and os.path.isfile(docx_path):
                try:
                    tables = self._service.parse_tables(docx_path)
                except Exception as e:
                    tables = []
                    self._set_status('解析记录表失败: %s: %s' % (type(e).__name__, e), error=True)
                self._mode_tables = tables
                for t in tables:
                    label = '%s（%s）' % (t.title or t.mode, t.mode)
                    self.cb_mode.addItem(label, t.index)
            self.cb_mode.setCurrentIndex(0)
        finally:
            self._updating_mode = False

    def _on_mode_changed(self, *_a):
        if self._updating_mode:
            return
        self._channel_overrides.clear()
        self._requirement_overrides.clear()
        self._reset_results()
        self._set_status('工作模式已切换，点击【开始计算】')

    def _on_auto_interval_toggled(self, checked):
        self.sb_ctrl.setEnabled(not checked)
        self.sb_bench.setEnabled(not checked)

    def _mode_arg(self):
        data = self.cb_mode.currentData()
        if data is None:
            return None
        try:
            return int(data)
        except (TypeError, ValueError):
            return None

    # ------------------------------------------------------------------
    # 计算调度（后台线程，复用已打开 TDMS 数据源）
    # ------------------------------------------------------------------
    def _build_kwargs(self):
        auto = self.chk_auto.isChecked()
        return {
            'ctrl_path': self._ctrl_path,
            'bench_path': self._bench_path,
            'docx_path': self._docx_path,
            'mode': self._mode_arg(),
            'ctrl_ms': None if auto else float(self.sb_ctrl.value()),
            'bench_ms': None if auto else float(self.sb_bench.value()),
            'channel_overrides': dict(self._channel_overrides),
            'requirement_overrides': dict(self._requirement_overrides),
            'outcome': self._outcome,
        }

    def _request_run(self):
        if self._busy:
            self._pending_run = True
            return
        missing = []
        if not self._ctrl_path or not os.path.isfile(self._ctrl_path):
            missing.append('控制器 TDMS')
        if not self._bench_path or not os.path.isfile(self._bench_path):
            missing.append('台架 TDMS')
        if not self._docx_path or not os.path.isfile(self._docx_path):
            missing.append('试验记录表 docx')
        if missing:
            self._set_status('请先选择: ' + '、'.join(missing), error=True)
            return
        self._busy = True
        self._set_busy(True)
        self._set_status('正在计算，请稍候…')
        kwargs = self._build_kwargs()
        bridge = _RecordBridge()
        _ACTIVE_BRIDGES.add(bridge)
        self._bridge = bridge
        bridge.done.connect(self._on_worker_done)
        t = threading.Thread(target=_record_worker, args=(bridge, kwargs, self._service),
                             daemon=True)
        t.start()

    @Slot(object)
    def _on_worker_done(self, outcome):
        self._busy = False
        self._bridge = None
        self._set_busy(False)
        if self._closing:
            return
        self._apply_outcome(outcome)
        if self._pending_run:
            self._pending_run = False
            self._request_run()

    def _set_busy(self, busy):
        for w in self._inputs:
            w.setEnabled(not busy)
        if not busy:
            self._on_auto_interval_toggled(self.chk_auto.isChecked())
        self.table.setEnabled(not busy)
        self.btn_start.setEnabled(not busy)
        if busy:
            self.btn_fill.setEnabled(False)
            self.btn_plot.setEnabled(False)
        else:
            self._update_buttons()

    def _update_buttons(self):
        ok = bool(self._outcome is not None and self._outcome.ok)
        if not self._busy:
            self.btn_fill.setEnabled(ok)
            self.btn_plot.setEnabled(ok)

    def _set_status(self, text, error=False):
        color = '#c0392b' if error else '#4a5568'
        self.lbl_status.setStyleSheet('color:%s;' % color)
        self.lbl_status.setText(text)

    # ------------------------------------------------------------------
    # 结果呈现
    # ------------------------------------------------------------------
    def _clear_table_rows(self):
        self._updating_table = True
        try:
            self.table.setRowCount(0)
        finally:
            self._updating_table = False
        self._row_widgets = {}
        self._table_key = None
        self._widget_table = None

    def _reset_results(self):
        if self._outcome is not None and not self._busy:
            try:
                self._outcome.close()
            except Exception:
                pass
        self._outcome = None
        self._clear_table_rows()
        self.txt_warnings.clear()
        self.lbl_table.setText('记录表: -')
        self.lbl_window.setText('载荷满足时段: -')
        self.lbl_interval.setText('采样间隔: -')
        self._draw_plot(None, None, '')
        self._update_buttons()

    def _apply_outcome(self, outcome):
        if outcome is None:
            self._reset_results()
            return
        if not outcome.ok:
            try:
                outcome.close()
            except Exception:
                pass
            self._outcome = None
            self._clear_table_rows()
            self.txt_warnings.setPlainText(outcome.error or '计算失败')
            self.lbl_table.setText('记录表: -')
            self.lbl_window.setText('载荷满足时段: -')
            self.lbl_interval.setText('采样间隔: -')
            self._draw_plot(None, None, '')
            self._set_status('计算失败: ' + (outcome.error or ''), error=True)
            self._update_buttons()
            return

        self._outcome = outcome
        table = outcome.table
        self._ensure_table(table, outcome)
        self._update_cells(table, outcome)

        self.lbl_table.setText('记录表: %s' % (table.title or table.mode))
        load_res = outcome.load_result
        if load_res is not None and load_res.ok:
            self.lbl_window.setText('载荷满足时段: %.2f s ~ %.2f s（时长 %.2f s）' % (
                load_res.t0, load_res.t1, load_res.duration))
        elif load_res is not None and load_res.message:
            self.lbl_window.setText('载荷满足时段: 未找到（%s）' % load_res.message)
        else:
            self.lbl_window.setText('载荷满足时段: -')
        self.lbl_interval.setText('采样间隔: 控制器 %.2f ms / 台架 %.2f ms' % (
            outcome.ctrl_ms or 0.0, outcome.bench_ms or 0.0))

        if outcome.warnings:
            self.txt_warnings.setPlainText('\n'.join(outcome.warnings))
        else:
            self.txt_warnings.setPlainText('无告警')

        span = (load_res.t0, load_res.t1) if (load_res is not None and load_res.ok) else None
        self._draw_plot(outcome.curves, span, table.title or table.mode)
        self._set_status('计算完成：已计算 %d 项试验值，曲线 %d 条' % (
            len(outcome.values), len(outcome.curves)))
        self._update_buttons()

    def _ensure_table(self, table, outcome):
        """表格结构变化时重建行与通道下拉框；同一张表只刷新行引用与数值"""
        key = (self._docx_path, table.index)
        new_rows = {r.row_idx: r for r in table.rows}
        if (key == self._table_key and self._widget_table is not None
                and set(new_rows) == set(self._row_widgets)):
            self._widget_table = table
            for rid, info in self._row_widgets.items():
                info['row'] = new_rows[rid]
            return
        self._updating_table = True
        try:
            self._table_key = key
            self._widget_table = table
            self._row_widgets = {}
            self.table.setRowCount(0)
            for r, row in enumerate(table.rows):
                self.table.insertRow(r)
                vals = [str(row.seq), row.name, row.sub or '', row.unit,
                        row.req_text, row.source_label]
                for c, text in enumerate(vals):
                    item = QTableWidgetItem(text)
                    if c != COL_REQ:
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if row.skip:
                        item.setForeground(QColor(150, 150, 150))
                    self.table.setItem(r, c, item)
                req_item = self.table.item(r, COL_REQ)

                # 试验值列
                value_item = QTableWidgetItem('')
                value_item.setFlags(value_item.flags() & ~Qt.ItemIsEditable)
                f = value_item.font()
                f.setBold(True)
                value_item.setFont(f)
                if row.skip:
                    value_item.setForeground(QColor(150, 150, 150))
                self.table.setItem(r, COL_VALUE, value_item)

                # 通道下拉框（数据源由备注决定：台架 / 控制器）
                combo = QComboBox()
                if row.is_time_quantity:
                    combo.addItem('时序计算（转速/起动命令）', None)
                    combo.setEnabled(False)
                else:
                    combo.addItem('（未匹配）', None)
                    src = outcome.bench if row.is_bench else outcome.ctrl
                    if src is not None and getattr(src, 'ok', False):
                        for ci in src.channels:
                            combo.addItem('%s / %s' % (ci.group, ci.name), ci)
                    combo.currentIndexChanged.connect(
                        lambda idx, _rid=row.row_idx, _c=combo, _row=row:
                        self._on_channel_combo_changed(_rid, _c, _row))
                self.table.setCellWidget(r, COL_CHANNEL, combo)
                if row.skip:
                    combo.setStyleSheet('color:#969696;')

                self._row_widgets[row.row_idx] = {
                    'row': row,
                    'table_row': r,
                    'req_item': req_item,
                    'value_item': value_item,
                    'combo': combo,
                }
        finally:
            self._updating_table = False

    def _update_cells(self, table, outcome):
        self._updating_table = True
        try:
            for rid, info in self._row_widgets.items():
                row = info['row']
                req_text = self._requirement_overrides.get(rid, row.req_text)
                if info['req_item'].text() != req_text:
                    info['req_item'].setText(req_text)
                if row.skip:
                    val_text = '（修正值不填）' if '修正' in (row.sub or '') else '（不填）'
                else:
                    val_text = outcome.values.get(rid, '')
                info['value_item'].setText(val_text)
                if row.is_time_quantity:
                    continue
                m = outcome.matches.get(rid)
                target = 0
                combo = info['combo']
                if m is not None and m.channel is not None:
                    for i in range(combo.count()):
                        ci = combo.itemData(i)
                        if ci is not None and getattr(ci, 'key', None) == m.channel.key:
                            target = i
                            break
                if combo.currentIndex() != target:
                    combo.setCurrentIndex(target)
        finally:
            self._updating_table = False

    def _draw_plot(self, curves, span, title):
        try:
            self._service.plot_curves(self._figure, curves or [], span=span, title=title or '')
            self._canvas.draw()
        except Exception as e:
            try:
                self._figure.clear()
                ax = self._figure.add_subplot(111)
                ax.set_title('绘图失败: %s' % e, fontsize=9)
                ax.set_xticks([])
                ax.set_yticks([])
                self._canvas.draw()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 手动修正：要求值 / 通道映射（修改后复用已打开数据源自动重算）
    # ------------------------------------------------------------------
    def _on_item_changed(self, item):
        if self._updating_table or item is None:
            return
        if item.column() != COL_REQ:
            return
        rid = None
        for key, info in self._row_widgets.items():
            if info['req_item'] is item:
                rid = key
                row = info['row']
                break
        if rid is None:
            return
        text = item.text().strip()
        if text == row.req_text:
            self._requirement_overrides.pop(rid, None)
        else:
            self._requirement_overrides[rid] = text
        self._set_status('要求值已修改，正在重新计算…')
        self._request_run()

    def _on_channel_combo_changed(self, row_idx, combo, row):
        if self._updating_table:
            return
        ci = combo.currentData()
        if ci is None:
            self._channel_overrides[row_idx] = None
        else:
            self._channel_overrides[row_idx] = (row.source_label, ci)
        self._set_status('通道映射已修改，正在重新计算…')
        self._request_run()

    # ------------------------------------------------------------------
    # 回填与导出（供按钮与测试调用）
    # ------------------------------------------------------------------
    def fill_to(self, output_path):
        """把当前试验值回填到记录表并另存；成功返回 True"""
        outcome = self._outcome
        if outcome is None or not outcome.ok:
            self._set_status('尚无计算结果，无法回填', error=True)
            return False
        if not output_path:
            return False
        try:
            if (os.path.normcase(os.path.abspath(output_path))
                    == os.path.normcase(os.path.abspath(self._docx_path))):
                self._set_status('请另存为新文件，不能覆盖原记录表模板', error=True)
                return False
            self._service.fill_docx(self._docx_path, outcome.table, outcome.values,
                                    output_path)
        except Exception as e:
            self._set_status('回填失败: %s: %s' % (type(e).__name__, e), error=True)
            return False
        self._set_status('已回填并保存: %s' % output_path)
        return True

    def save_plot_to(self, output_path):
        """保存当前曲线图；成功返回 True"""
        if not output_path:
            return False
        try:
            self._service.save_plot(self._figure, output_path, dpi=150)
        except Exception as e:
            self._set_status('保存曲线图失败: %s: %s' % (type(e).__name__, e), error=True)
            return False
        self._set_status('已保存曲线图: %s' % output_path)
        return True

    def _on_fill_clicked(self):
        if self._docx_path:
            base, _ext = os.path.splitext(self._docx_path)
            default = base + '_自动录取.docx'
        else:
            default = '记录表_自动录取.docx'
        path, _ = QFileDialog.getSaveFileName(
            self, '回填并另存记录表', default, 'Word 文档 (*.docx)')
        if path:
            self.fill_to(path)

    def _on_plot_clicked(self):
        if self._docx_path:
            base, _ext = os.path.splitext(self._docx_path)
            default = base + '_曲线.png'
        else:
            default = '自动录取曲线.png'
        path, _ = QFileDialog.getSaveFileName(
            self, '保存曲线图', default, 'PNG 图片 (*.png);;所有文件 (*.*)')
        if path:
            self.save_plot_to(path)

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def closeEvent(self, event):
        self._closing = True
        if self._bridge is not None:
            try:
                self._bridge.owner_closed = True
            except Exception:
                pass
        if self._outcome is not None:
            try:
                self._outcome.close()
            except Exception:
                pass
            self._outcome = None
        self._bridge = None
        super().closeEvent(event)
