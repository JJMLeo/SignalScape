# -*- coding: utf-8 -*-
"""SignalScape (PySide2 版) 自动化测试。

运行::

    python -m unittest discover -s tests -v

说明：
* 使用 QT_QPA_PLATFORM=offscreen，无需真实显示设备；
* 屏蔽 QMessageBox，避免测试被模态对话框阻塞；
* 样本文件由 tests/make_fixtures.py 生成到 tests/fixtures/。
"""
import datetime
import os
import sys
import types
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
FIXTURES = os.path.join(ROOT, 'tests', 'fixtures')

from PySide2.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

import numpy as np  # noqa: E402

import SignalScape as ss  # noqa: E402
from app.ui.views import plot_view as plot_view_mod  # noqa: E402

# 屏蔽所有模态对话框，防止测试阻塞
_ss_info = ss.QMessageBox.information
_ss_critical = ss.QMessageBox.critical
ss.QMessageBox.information = staticmethod(lambda *a, **k: None)
ss.QMessageBox.critical = staticmethod(lambda *a, **k: None)

TDMS_PATH = os.path.join(FIXTURES, 'sample.tdms')
XLSX_PATH = os.path.join(FIXTURES, 'sample.xlsx')
MIDNIGHT_PATH = os.path.join(FIXTURES, 'midnight.xlsx')


def _fake_panel(data):
    """构造一个仅含 original_data 的伪 plot panel（用于纯函数测试）"""
    return types.SimpleNamespace(original_data=data)


class TestParseHms(unittest.TestCase):
    def test_hms_text(self):
        self.assertAlmostEqual(ss.DataManager._parse_hms_to_seconds('1:02:03'), 3723.0)

    def test_hm_text(self):
        self.assertAlmostEqual(ss.DataManager._parse_hms_to_seconds('12:30'), 45000.0)

    def test_fractional_seconds(self):
        self.assertAlmostEqual(ss.DataManager._parse_hms_to_seconds('00:00:01.5'), 1.5)

    def test_reject_trailing_junk(self):
        """非法后缀不应被静默截断为合法时间"""
        self.assertIsNone(ss.DataManager._parse_hms_to_seconds('1:02:03abc'))

    def test_plain_seconds(self):
        self.assertAlmostEqual(ss.DataManager._parse_hms_to_seconds(123.5), 123.5)

    def test_excel_day_fraction(self):
        self.assertAlmostEqual(ss.DataManager._parse_hms_to_seconds(0.5), 43200.0)

    def test_time_object(self):
        self.assertAlmostEqual(
            ss.DataManager._parse_hms_to_seconds(datetime.time(1, 2, 3)), 3723.0)

    def test_invalid(self):
        self.assertIsNone(ss.DataManager._parse_hms_to_seconds('abc'))
        self.assertIsNone(ss.DataManager._parse_hms_to_seconds(None))


class TestMonotonicSeconds(unittest.TestCase):
    def test_normal(self):
        arr = np.array([0.0, 1.0, 2.0, 3.0])
        out = ss.DataManager._to_monotonic_seconds(arr)
        np.testing.assert_allclose(out, [0.0, 1.0, 2.0, 3.0])

    def test_cross_midnight(self):
        """23:59:58 → 00:00:03 跨零点应连续递增，不能出现负数"""
        arr = np.array([86398.0, 86399.0, 0.0, 1.0, 2.0, 3.0])
        out = ss.DataManager._to_monotonic_seconds(arr)
        np.testing.assert_allclose(out, [0.0, 1.0, 2.0, 3.0, 4.0, 5.0])

    def test_always_increasing(self):
        arr = np.array([10.0, 9.0, 8.0])
        out = ss.DataManager._to_monotonic_seconds(arr)
        self.assertTrue(np.all(np.diff(out) > 0))


class TestDownsample(unittest.TestCase):
    def test_short_data_untouched(self):
        x = np.linspace(0, 10, 100)
        y = np.sin(x)
        ox, oy = ss.MatplotlibPlotPanel._downsample(x, y, threshold=1000)
        self.assertIs(ox, x)
        self.assertIs(oy, y)

    def test_output_shape_and_endpoints(self):
        x = np.linspace(0, 100, 5000)
        y = np.sin(x) + np.linspace(0, 5, 5000)
        ox, oy = ss.MatplotlibPlotPanel._downsample(x, y, threshold=1000)
        self.assertEqual(len(ox), 1000)
        self.assertEqual(len(oy), 1000)
        self.assertAlmostEqual(ox[0], x[0])
        self.assertAlmostEqual(ox[-1], x[-1])
        self.assertAlmostEqual(oy[0], y[0])
        self.assertAlmostEqual(oy[-1], y[-1])

    def test_no_nan(self):
        """各种桶大小组合下都不能产出 NaN（空切片 mean 会导致静默失真）"""
        for n, th in ((1001, 1000), (5000, 1000), (10000, 999), (12345, 4000)):
            x = np.linspace(0, 100, n)
            y = np.sin(x)
            ox, oy = ss.MatplotlibPlotPanel._downsample(x, y, threshold=th)
            self.assertEqual(len(ox), th)
            self.assertFalse(np.any(np.isnan(ox)), msg='x 含 NaN: n=%d th=%d' % (n, th))
            self.assertFalse(np.any(np.isnan(oy)), msg='y 含 NaN: n=%d th=%d' % (n, th))

    def test_shape_preserved(self):
        """降采样必须保留波形特征（极值不丢失）"""
        n = 20000
        x = np.linspace(0, 20, n)
        y = np.sin(x) * 10
        ox, oy = ss.MatplotlibPlotPanel._downsample(x, y, threshold=4000)
        self.assertGreater(oy.max(), 9.5)
        self.assertLess(oy.min(), -9.5)


class TestDataManagerCache(unittest.TestCase):
    def test_put_cache_bounded(self):
        dm = ss.DataManager()
        limit = getattr(ss.Config, 'CACHE_MAX_ITEMS', None)
        self.assertIsNotNone(limit, 'Config 缺少 CACHE_MAX_ITEMS')
        for i in range(limit + 20):
            dm._put_cache(('f', 'g', str(i)), np.zeros(8))
        self.assertLessEqual(len(dm._data_cache), limit)

    def test_cache_lru_order(self):
        dm = ss.DataManager()
        limit = ss.Config.CACHE_MAX_ITEMS
        for i in range(limit):
            dm._put_cache(('f', 'g', str(i)), np.zeros(8))
        dm._put_cache(('f', 'g', 'new'), np.ones(8))
        self.assertIn(('f', 'g', 'new'), dm._data_cache)
        self.assertNotIn(('f', 'g', '0'), dm._data_cache)

    def test_get_unknown_channel_returns_none(self):
        dm = ss.DataManager()
        self.assertIsNone(dm.get_channel_data('nope', 'g', 'c'))

    def test_unload_releases_cache(self):
        dm = ss.DataManager()
        dm._put_cache(('f', 'g', 'c'), np.zeros(8))
        dm.files_data['f'] = {'g': {}}
        dm.unload_file('f')
        self.assertEqual(len(dm._data_cache), 0)


class TestDataManagerLoad(unittest.TestCase):
    def setUp(self):
        self.dm = ss.DataManager()

    def test_load_tdms(self):
        self.assertTrue(self.dm.load_tdms_file(TDMS_PATH))
        self.assertIn('sample.tdms', self.dm.files_data)
        group = self.dm.files_data['sample.tdms']['试验组']
        self.assertIn('温度', group)
        self.assertIn('压力', group)

    def test_filter_rules_applied(self):
        self.dm.load_tdms_file(TDMS_PATH)
        group = self.dm.files_data['sample.tdms']['试验组']
        # 通配符过滤已移除：状态通道不再被默认隐藏
        self.assertIn('转速_status', group)
        self.assertNotIn('故障标志', group)       # 命中导入选项关键词「故障」

    def test_channel_values(self):
        self.dm.load_tdms_file(TDMS_PATH)
        data = self.dm.get_channel_data('sample.tdms', '试验组', '温度')
        self.assertIsNotNone(data)
        self.assertEqual(len(data), 1000)
        self.assertAlmostEqual(data[0], 50.0, places=5)

    def test_dispatch_by_extension(self):
        """load_file_by_ext 应按扩展名分派，Excel 不能走 TDMS 加载流程"""
        self.assertTrue(self.dm.load_file_by_ext(XLSX_PATH))
        self.assertTrue(self.dm.load_file_by_ext(TDMS_PATH))
        self.assertFalse(self.dm.load_file_by_ext('unknown.bin'))

    def test_unload_closes_tdms(self):
        self.dm.load_tdms_file(TDMS_PATH)
        self.dm.unload_file('sample.tdms')
        self.assertNotIn('sample.tdms', self.dm.tdms_files)


class TestExcelLoad(unittest.TestCase):
    def setUp(self):
        self.dm = ss.DataManager()

    def test_load_xlsx(self):
        self.assertTrue(self.dm.load_excel_file(XLSX_PATH))
        file_data = self.dm.files_data['sample.xlsx']
        group_name = list(file_data.keys())[0]
        self.assertIn('温度', file_data[group_name])
        self.assertIn('压力', file_data[group_name])
        self.assertIn('状态_status', file_data[group_name])

    def test_time_axis_length_matches(self):
        self.dm.load_excel_file(XLSX_PATH)
        (axis,) = list(self.dm.xls_time_axis.values())
        self.assertEqual(len(axis), 50)
        self.assertTrue(np.all(np.diff(axis) > 0))
        self.assertAlmostEqual(axis[0], 0.0)

    def test_midnight_time_axis(self):
        """跨零点数据的时间轴必须单调递增"""
        self.dm.load_excel_file(MIDNIGHT_PATH)
        (axis,) = list(self.dm.xls_time_axis.values())
        self.assertEqual(len(axis), 6)
        self.assertTrue(np.all(np.diff(axis) > 0), '跨零点时间轴出现回退: %s' % axis)
        self.assertAlmostEqual(axis[0], 0.0)
        self.assertAlmostEqual(axis[-1], 5.0)

    def test_empty_cell_becomes_nan(self):
        self.dm.load_excel_file(XLSX_PATH)
        data = self.dm.get_channel_data('sample.xlsx',
                                        list(self.dm.files_data['sample.xlsx'].keys())[0],
                                        '压力')
        self.assertTrue(np.isnan(data[10]))

    def test_messages_instead_of_dialogs(self):
        """Excel 加载不得直接弹窗（工作线程调用会崩），改为收集消息"""
        self.dm.load_excel_file(XLSX_PATH)
        self.assertIsInstance(getattr(self.dm, '_last_messages', None), list)
        self.assertFalse(hasattr(self.dm, '_used_message_box'))


class TestEffectiveValue(unittest.TestCase):
    def setUp(self):
        x = np.arange(0, 10, 0.1)
        self.panel = _fake_panel({'ch': {'x': x, 'y': np.sin(x)},
                                  'empty': {'x': np.array([]), 'y': np.array([])}})
        self.calc = ss.MatplotlibPlotPanel._calc_effective_value

    def test_instant_value_two_decimals(self):
        val = self.calc(self.panel, 'ch', 1.0, 0.0, decimals=2)
        self.assertEqual(val, '0.84')

    def test_default_precision(self):
        val = self.calc(self.panel, 'ch', 1.0, 0.0)
        self.assertEqual(val, '0.841471')

    def test_window_mean(self):
        val = self.calc(self.panel, 'ch', 5.0, 1.0, decimals=4)
        x = np.arange(0, 10, 0.1)
        expect = np.mean(np.sin(x)[(x >= 4.0) & (x <= 6.0)])
        self.assertEqual(val, '%.4f' % expect)

    def test_out_of_range(self):
        self.assertIsNone(self.calc(self.panel, 'ch', 100.0, 1.0))

    def test_empty_channel(self):
        self.assertIsNone(self.calc(self.panel, 'empty', 1.0, 1.0))


class TestMainWindow(unittest.TestCase):
    """每个用例使用独立窗口，避免相互污染"""

    def setUp(self):
        self.win = ss.SignalScapeMainWindow()

    def tearDown(self):
        try:
            self.win.close()
        except Exception:
            pass

    def test_window_title_has_version(self):
        self.assertIn(ss.APP_VERSION, self.win.windowTitle())
        self.assertIn('轻量可视化数据分析工具', self.win.windowTitle())

    def test_auto_record_entry(self):
        """主界面应提供性能数据自动录取按钮入口"""
        from PySide2.QtWidgets import QPushButton
        texts = [b.text() for b in self.win.findChildren(QPushButton)]
        self.assertTrue(any(t.startswith('性能数据自动录取') for t in texts), texts)
        self.assertTrue(callable(getattr(self.win, '_on_auto_record', None)))

    def test_load_and_plot(self):
        win = self.win
        self.assertTrue(win.data_manager.load_tdms_file(TDMS_PATH))
        win._update_channel_tree('sample.tdms')
        item = self._find_channel(win, '温度')
        self.assertIsNotNone(item)
        win._add_channel_to_grid(item)
        self.assertGreater(win.param_panel.grid.rowCount(), 0)
        win._plot_selected_channels()
        self.assertGreater(len(win.plot_panel.current_plots), 0)

    def test_filter_settings_entry_removed(self):
        """数据筛选设置（通配符过滤）已移除，仅保留导入选项关键词过滤"""
        from PySide2.QtWidgets import QPushButton
        self.assertFalse(hasattr(ss, 'FilterConfigDialog'))
        texts = [b.text() for b in self.win.findChildren(QPushButton)]
        self.assertFalse(any('数据筛选设置' in t for t in texts), texts)
        self.assertFalse(hasattr(self.win, '_on_filter_settings'))
        dm = ss.DataManager()
        self.assertFalse(hasattr(dm, 'exclude_patterns'))
        self.assertFalse(hasattr(dm, 'filter_enabled'))

    def test_plot_empty_channel_does_not_crash(self):
        pp = self.win.plot_panel
        plots = [
            {'x_data': np.linspace(0, 10, 100), 'y_data': np.linspace(0, 1, 100), 'name': 'a'},
            {'x_data': np.array([]), 'y_data': np.array([]), 'name': 'empty'},
        ]
        params = {'a': {'color': '#1f77b4', 'linestyle': '-', 'linewidth': 0.5,
                        'legend_name': 'a', 'sample_time': 20.0},
                  'empty': {'color': '#ff7f0e', 'linestyle': '-', 'linewidth': 0.5,
                            'legend_name': 'empty', 'sample_time': 20.0}}
        pp.plot(plots, params, set(), set())
        self.assertIn('a', pp.current_plots)

    def test_per_channel_actual_value_mode(self):
        """勾选单个通道显示实际值时，其余通道仍应保持百分比归一化"""
        pp = self.win.plot_panel
        x = np.linspace(0, 10, 500)
        plots = [
            {'x_data': x, 'y_data': np.sin(x), 'name': 'a'},
            {'x_data': x, 'y_data': np.cos(x) * 100 + 500, 'name': 'b'},
        ]
        params = {n: {'color': '#1f77b4', 'linestyle': '-', 'linewidth': 0.5,
                      'legend_name': n, 'sample_time': 20.0} for n in ('a', 'b')}
        pp.plot(plots, params, {'b'}, set())
        self.assertIn('b', pp.right_axes_dict)
        ya = pp.current_plots['a'].get_ydata()
        self.assertGreaterEqual(ya.min(), -1e-9)
        self.assertLessEqual(ya.max(), 100.0 + 1e-9)

    def test_record_lines(self):
        pp = self.win.plot_panel
        pp.record_lines = [{'x': 2.0}]
        pp._update_record_lines()
        self.assertGreater(len(pp.record_artists), 0)
        pp.record_lines = []
        pp._update_record_lines()

    def test_record_line_add_and_delete_entry(self):
        """数据录取线应支持通过工具栏入口删除（可连续删除多条）"""
        from PySide2.QtWidgets import QPushButton
        win, pp = self._load_plot_two_channels()
        texts = [b.text() for b in pp.findChildren(QPushButton)]
        self.assertTrue(any('删除录取线' in t for t in texts), texts)
        pp._on_add_record_line()
        pp._on_add_record_line()
        self.assertEqual(len(pp.record_lines), 2)
        self.assertGreater(len(pp.record_artists), 0)
        pp.delete_record_btn.click()
        self.assertEqual(len(pp.record_lines), 1)
        self.assertTrue(pp.remove_record_line(0))
        self.assertEqual(len(pp.record_lines), 0)
        self.assertEqual(len(pp.record_artists), 0)
        # 无录取线时删除不应抛异常（QMessageBox 已在测试模块中屏蔽）
        self.assertFalse(pp._on_delete_record_line())

    def test_effective_value_settings_apply(self):
        """修改有效值计算方式与显示阴影后应立即作用于参数表格与红/蓝竖直线"""
        from app.ui import main_window as main_window_mod
        from app.services.analysis_service import AnalysisService
        win, pp = self._load_plot_two_channels()
        pp.red_line_check.setChecked(True)
        pp.red_line_x = 2.0
        pp._update_vertical_lines()
        win.param_panel.update_vertical_line_values(2.0, None)
        self.assertIsNone(pp.red_shadow)
        old_eff = win.param_panel.grid.item(0, 15).text()

        class _FakeDialog(object):
            def __init__(self, parent, data_manager):
                pass

            def exec_(self):
                return ss.QDialog.Accepted

            def GetSelectedMethod(self):
                return ('前后1秒平均值', 1.0, True)

        orig_dlg = main_window_mod.EffectiveValueDialog
        main_window_mod.EffectiveValueDialog = _FakeDialog
        try:
            win._on_effective_value_settings()
        finally:
            main_window_mod.EffectiveValueDialog = orig_dlg

        self.assertEqual(win.data_manager.effective_value_method, '前后1秒平均值')
        self.assertEqual(win.data_manager.effective_value_window, 1.0)
        self.assertTrue(win.data_manager.show_effective_shadow)
        self.assertTrue(pp.show_shadow_check.isChecked())
        self.assertIsNotNone(pp.red_shadow)
        expected = AnalysisService.calc_effective_value(
            pp.original_data, win.param_panel.grid.item(0, 0).text(), 2.0, 1.0, decimals=4)
        self.assertEqual(win.param_panel.grid.item(0, 15).text(), expected)
        self.assertNotEqual(win.param_panel.grid.item(0, 15).text(), old_eff)
        # 实际对话框选择值也能正确读取
        dlg = ss.EffectiveValueDialog(win, win.data_manager)
        try:
            dlg._radio_buttons[1].setChecked(True)
            dlg.shadow_check.setChecked(True)
            self.assertEqual(dlg.GetSelectedMethod(), ('前后1秒平均值', 1.0, True))
        finally:
            dlg.close()

    def test_zoom_mode_buttons_mutually_exclusive(self):
        """缩放模式按钮应互斥切换：横轴缩放 / 纵轴缩放 / 框选放大"""
        from PySide2.QtWidgets import QPushButton
        win, pp = self._load_plot_two_channels()
        texts = [b.text() for b in pp.findChildren(QPushButton)]
        for label in ('横轴缩放', '纵轴缩放', '框选放大'):
            self.assertIn(label, texts)
        self.assertEqual(pp.zoom_mode, 'x')
        self.assertTrue(pp.zoom_mode_buttons['x'].isChecked())
        pp.zoom_mode_buttons['y'].click()
        self.assertEqual(pp.zoom_mode, 'y')
        self.assertTrue(pp.zoom_mode_buttons['y'].isChecked())
        self.assertFalse(pp.zoom_mode_buttons['x'].isChecked())
        self.assertFalse(pp.zoom_mode_buttons['box'].isChecked())
        pp.zoom_mode_buttons['box'].click()
        self.assertEqual(pp.zoom_mode, 'box')
        self.assertTrue(pp.zoom_mode_buttons['box'].isChecked())
        self.assertFalse(pp.zoom_mode_buttons['y'].isChecked())

    def _drag_zoom(self, pp, mode, x0, y0, x1, y1):
        """模拟左键按下-拖动-释放完成一次拖拽缩放"""
        pp.set_zoom_mode(mode)
        press = types.SimpleNamespace(inaxes=pp.axes, xdata=x0, ydata=y0,
                                      button=1, dblclick=False)
        move = types.SimpleNamespace(inaxes=pp.axes, xdata=x1, ydata=y1,
                                     button=1, dblclick=False)
        pp._on_mouse_press(press)
        pp._on_mouse_motion(move)
        pp._on_mouse_release(move)

    def test_drag_x_zoom_axis_lock_survives_replot(self):
        """横轴拖拽缩放后坐标轴锁定：改样式/删参数/清空/再添加重绘都不改变锁定坐标"""
        win, pp = self._load_plot_two_channels()
        x0, x1 = pp.axes.get_xlim()
        y0, y1 = pp.axes.get_ylim()
        tx0, tx1 = x0 + 0.1 * (x1 - x0), x0 + 0.4 * (x1 - x0)
        ty = y0 + 0.5 * (y1 - y0)
        self._drag_zoom(pp, 'x', tx0, ty, tx1, ty)
        self.assertAlmostEqual(pp.axes.get_xlim()[0], tx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], tx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], y0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], y1)
        lock = dict(pp._axis_lock)
        self.assertEqual(lock['xlim'], tuple(pp.axes.get_xlim()))
        self.assertEqual(lock['ylim'], tuple(pp.axes.get_ylim()))

        # 调整颜色/线型后重绘：保持锁定坐标
        grid = win.param_panel.grid
        grid.item(0, 4).setText('#ff0000')
        grid.item(0, 5).setText('虚线')
        win._plot_selected_channels()
        self.assertAlmostEqual(pp.axes.get_xlim()[0], tx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], tx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], y0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], y1)

        # 删除一个参数后重绘：仍保持锁定坐标
        win.param_panel._on_remove_channel(1)
        win._plot_selected_channels()
        self.assertAlmostEqual(pp.axes.get_xlim()[0], tx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], tx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], y0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], y1)

        # 删除全部参数（clear_plot 默认保留锁定）后重新添加参数：仍保持锁定
        win.param_panel._on_remove_channel(0)
        win._plot_selected_channels()
        self.assertEqual(win.param_panel.grid.rowCount(), 0)
        self.assertIsNotNone(pp._axis_lock)
        self.assertAlmostEqual(pp.axes.get_xlim()[0], tx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], tx1)
        item = self._find_channel(win, '压力')
        self.assertIsNotNone(item)
        win._add_channel_to_grid(item)
        win._plot_selected_channels()
        self.assertAlmostEqual(pp.axes.get_xlim()[0], tx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], tx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], y0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], y1)

    def test_drag_y_and_box_zoom_and_double_click_reset(self):
        """纵轴拖拽缩放、框选放大与双击取消缩放解锁"""
        win, pp = self._load_plot_two_channels()
        x0, x1 = pp.axes.get_xlim()
        y0, y1 = pp.axes.get_ylim()
        ty0, ty1 = y0 + 0.2 * (y1 - y0), y0 + 0.7 * (y1 - y0)
        self._drag_zoom(pp, 'y', x0 + 0.5 * (x1 - x0), ty0,
                        x0 + 0.6 * (x1 - x0), ty1)
        self.assertAlmostEqual(pp.axes.get_xlim()[0], x0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], x1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], ty0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], ty1)
        win._plot_selected_channels()
        self.assertAlmostEqual(pp.axes.get_ylim()[0], ty0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], ty1)

        bx0, bx1 = x0 + 0.15 * (x1 - x0), x0 + 0.6 * (x1 - x0)
        by0, by1 = y0 + 0.1 * (y1 - y0), y0 + 0.8 * (y1 - y0)
        self._drag_zoom(pp, 'box', bx0, by0, bx1, by1)
        self.assertAlmostEqual(pp.axes.get_xlim()[0], bx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], bx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], by0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], by1)
        win._plot_selected_channels()
        self.assertAlmostEqual(pp.axes.get_xlim()[0], bx0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], bx1)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], by0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], by1)

        # 双击曲线区域：取消缩放并解除锁定，恢复完整范围
        dbl = types.SimpleNamespace(inaxes=pp.axes, xdata=(bx0 + bx1) / 2,
                                    ydata=(by0 + by1) / 2, button=1, dblclick=True)
        pp._on_mouse_press(dbl)
        self.assertIsNone(pp._zoom_drag)
        pp._on_navigation(dbl)
        self.assertIsNone(pp._axis_lock)
        self.assertAlmostEqual(pp.axes.get_xlim()[0], x0)
        self.assertAlmostEqual(pp.axes.get_xlim()[1], x1, places=2)
        self.assertAlmostEqual(pp.axes.get_ylim()[0], y0)
        self.assertAlmostEqual(pp.axes.get_ylim()[1], y1)

    def test_export_effective_values_includes_record_time(self):
        """录取线导出的行名必须内含采样时刻，便于追溯"""
        win = self.win
        self.assertTrue(win.data_manager.load_tdms_file(TDMS_PATH))
        win._update_channel_tree('sample.tdms')
        item = self._find_channel(win, '温度')
        self.assertIsNotNone(item)
        win._add_channel_to_grid(item)
        win._plot_selected_channels()
        pp = win.plot_panel
        pp.record_lines = [{'x': 5.0}, {'x': 3.456}]
        tmp = os.path.join(FIXTURES, '_tmp_export.csv')
        try:
            pp._export_effective_values_csv(tmp, False, False)
            with open(tmp, encoding='utf-8-sig') as f:
                content = f.read()
            # 两条录取线按时刻排序：3.456 在前
            self.assertIn('数据录取1有效值(3.456s)', content)
            self.assertIn('数据录取2有效值(5.000s)', content)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def test_open_file_with_default_app(self):
        """打开导出文件的辅助方法不应抛异常（存在/不存在的文件都要优雅处理）"""
        pp = self.win.plot_panel
        tmp = os.path.join(FIXTURES, '_tmp_open_test.txt')
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('test')
        try:
            pp._open_file_with_default_app(tmp)
            pp._open_file_with_default_app('Z:/不存在的/文件.csv')  # 只应记日志/提示，不抛
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def test_close_releases_data(self):
        win = self.win
        win.data_manager.load_tdms_file(TDMS_PATH)
        win.close()
        self.assertEqual(len(win.data_manager.files_data), 0)

    # ------------------------------------------------------------------
    # 主程序导出 / 格式化图表 / 使用说明
    # ------------------------------------------------------------------
    def _load_plot_two_channels(self):
        """加载 sample.tdms 并把 温度、压力 两通道加入参数表格并绘制"""
        win = self.win
        self.assertTrue(win.data_manager.load_tdms_file(TDMS_PATH))
        win._update_channel_tree('sample.tdms')
        for name in ('温度', '压力'):
            item = self._find_channel(win, name)
            self.assertIsNotNone(item)
            win._add_channel_to_grid(item)
        win._plot_selected_channels()
        return win, win.plot_panel

    def test_main_program_export_data_csv_format(self):
        """导出数据：UTF-8 BOM、按采样间隔分组（空列分隔）、6 位小数、主程序按钮入口"""
        import re
        win, pp = self._load_plot_two_channels()
        grid = win.param_panel.grid
        self.assertEqual(grid.rowCount(), 2)
        # 同文件通道采样间隔 UI 会联动同步，这里屏蔽信号构造两个不同间隔分组
        grid.blockSignals(True)
        try:
            grid.item(0, 1).setText('20')
            grid.item(1, 1).setText('40')
        finally:
            grid.blockSignals(False)
        tmp = os.path.join(FIXTURES, '_tmp_export_data.csv')
        tmp_btn = os.path.join(FIXTURES, '_tmp_export_data_btn.csv')
        for p in (tmp, tmp_btn):
            if os.path.exists(p):
                os.remove(p)
        orig_qfd = plot_view_mod.QFileDialog
        try:
            pp._export_data_advanced(tmp)
            with open(tmp, 'rb') as f:
                raw = f.read()
            self.assertTrue(raw.startswith(b'\xef\xbb\xbf'), 'CSV 应带 UTF-8 BOM')
            lines = raw.decode('utf-8-sig').splitlines()
            self.assertEqual(lines[0], '时间(20.0ms),温度,,时间(40.0ms),压力')
            self.assertEqual(lines[1], '0.000000,50.000000,,0.000000,105.000000')
            self.assertEqual(len(lines), 1 + 1000)
            self.assertTrue(re.fullmatch(r'\d+\.\d{6}', lines[2].split(',')[1]))
            # 主程序「导出数据」按钮入口
            plot_view_mod.QFileDialog = types.SimpleNamespace(
                getSaveFileName=lambda *a, **k: (tmp_btn, 'CSV files (*.csv)'))
            pp._show_export_success = lambda *a, **k: None
            pp.on_export_data()
            self.assertTrue(os.path.exists(tmp_btn))
            self.assertGreater(os.path.getsize(tmp_btn), 1000)
        finally:
            plot_view_mod.QFileDialog = orig_qfd
            for p in (tmp, tmp_btn):
                if os.path.exists(p):
                    os.remove(p)

    def test_main_program_export_effective_values_csv_format(self):
        """导出有效值：红/蓝轴数值与有效值、数据录取线按时刻排序、行名内嵌时刻"""
        import csv
        import re
        win, pp = self._load_plot_two_channels()
        pp.red_line_x = 2.0
        pp.blue_line_x = 6.0
        win.param_panel.update_vertical_line_values(2.0, 6.0)
        pp.record_lines = [{'x': 5.0}, {'x': 1.0}]
        tmp = os.path.join(FIXTURES, '_tmp_export_eff.csv')
        tmp_btn = os.path.join(FIXTURES, '_tmp_export_eff_btn.csv')
        for p in (tmp, tmp_btn):
            if os.path.exists(p):
                os.remove(p)
        orig_qfd = plot_view_mod.QFileDialog
        try:
            pp._export_effective_values_csv(tmp, True, True)
            with open(tmp, 'rb') as f:
                raw = f.read()
            self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
            with open(tmp, encoding='utf-8-sig', newline='') as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ['参数名称', '温度', '压力'])
            self.assertEqual([r[0] for r in rows[1:]], [
                '红轴数值(2.000s)', '红轴有效值(2.000s)',
                '蓝轴数值(6.000s)', '蓝轴有效值(6.000s)',
                '数据录取1有效值(1.000s)', '数据录取2有效值(5.000s)',
            ])
            for r in rows[1:]:
                self.assertEqual(len(r), 3)
                for cell in r[1:]:
                    self.assertTrue(re.fullmatch(r'-?\d+(\.\d+)?', cell),
                                    '非数值或 N/A: %r' % cell)
            # 主程序「导出有效值」按钮入口
            plot_view_mod.QFileDialog = types.SimpleNamespace(
                getSaveFileName=lambda *a, **k: (tmp_btn, 'CSV files (*.csv)'))
            pp._show_export_success = lambda *a, **k: None
            pp.on_export_effective_values()
            self.assertTrue(os.path.exists(tmp_btn))
            self.assertGreater(os.path.getsize(tmp_btn), 200)
        finally:
            plot_view_mod.QFileDialog = orig_qfd
            for p in (tmp, tmp_btn):
                if os.path.exists(p):
                    os.remove(p)

    def test_main_program_formatted_chart_export(self):
        """格式化图表导出：字体实时预览、PNG/JPG/PDF 保存、导出后恢复字体状态"""
        win, pp = self._load_plot_two_channels()
        legend = pp.axes.get_legend()
        self.assertIsNotNone(legend)
        # 1) 保存设置对话框：字号修改实时应用到绘图区
        dlg = ss.SaveImageDialog(win, pp)
        try:
            dlg.axis_font_size.setValue(12)
            dlg.legend_font_size.setValue(10)
            self.assertEqual(dlg.get_settings(),
                             {'axis_font_size': 12, 'legend_font_size': 10})
            self.assertEqual(pp.axes.xaxis.label.get_fontsize(), 12.0)
            self.assertEqual(pp.axes.yaxis.label.get_fontsize(), 12.0)
            self.assertEqual(pp.axes.xaxis.get_ticklabels()[0].get_fontsize(), 12.0)
            self.assertEqual(legend.get_texts()[0].get_fontsize(), 10.0)
        finally:
            dlg.close()

        # 2) 主程序「保存图像」入口：模拟确认设置与文件选择，导出三种格式
        before_axis = pp.axes.xaxis.label.get_fontsize()
        before_legend = legend.get_texts()[0].get_fontsize()

        class _FakeSaveImageDialog(object):
            def __init__(self, parent, plot_panel):
                pass

            def exec_(self):
                return ss.QDialog.Accepted

            def get_settings(self):
                return {'axis_font_size': 13, 'legend_font_size': 9}

        orig_dlg = plot_view_mod.SaveImageDialog
        orig_qfd = plot_view_mod.QFileDialog
        plot_view_mod.SaveImageDialog = _FakeSaveImageDialog
        pp._show_export_success = lambda *a, **k: None
        targets = []
        try:
            for ext, magic in (('png', b'\x89PNG\r\n\x1a\n'),
                               ('jpg', b'\xff\xd8'),
                               ('pdf', b'%PDF')):
                target = os.path.join(FIXTURES, '_tmp_formatted.' + ext)
                targets.append(target)
                if os.path.exists(target):
                    os.remove(target)
                plot_view_mod.QFileDialog = types.SimpleNamespace(
                    getSaveFileName=lambda *a, _t=target, **k: (_t, ''))
                pp.on_save_image()
                self.assertTrue(os.path.exists(target), ext)
                self.assertGreater(os.path.getsize(target), 1000, ext)
                with open(target, 'rb') as f:
                    head = f.read(8)
                self.assertTrue(head.startswith(magic), '%s 文件头不正确' % ext)
                # 导出完成后恢复原字体设置
                self.assertAlmostEqual(pp.axes.xaxis.label.get_fontsize(), before_axis)
                self.assertAlmostEqual(legend.get_texts()[0].get_fontsize(),
                                       before_legend)
        finally:
            plot_view_mod.SaveImageDialog = orig_dlg
            plot_view_mod.QFileDialog = orig_qfd
            for p in targets:
                if os.path.exists(p):
                    os.remove(p)

    def test_user_guide_has_export_and_autorecord_sections(self):
        """内置使用教程应含数据导出（含格式化图表）与性能数据自动录取说明"""
        sections = dict(ss.UserGuideDialog.GUIDE_SECTIONS)
        self.assertIn('性能数据自动录取', sections)
        export_text = '\n'.join(sections['数据导出'])
        self.assertIn('UTF-8', export_text)
        self.assertIn('6 位小数', export_text)
        self.assertIn('数据录取线', export_text)
        self.assertIn('300 DPI', export_text)
        self.assertIn('PNG / JPG / PDF', export_text)
        self.assertIn('打开文件', export_text)
        auto_text = '\n'.join(sections['性能数据自动录取'])
        self.assertIn('Ctrl+R', auto_text)
        self.assertIn('回填并另存 docx', auto_text)
        self.assertIn('载荷满足时段', auto_text)
        quick_text = '\n'.join(sections['快速入门'])
        self.assertIn('Ctrl+R', quick_text)
        self.assertIn('轻量可视化数据分析工具', quick_text)

    @staticmethod
    def _find_channel(win, name):
        root = win.channel_tree.invisibleRootItem()
        for fi in range(root.childCount()):
            file_item = root.child(fi)
            for gi in range(file_item.childCount()):
                group_item = file_item.child(gi)
                for ci in range(group_item.childCount()):
                    ch = group_item.child(ci)
                    if ch.text(0) == name:
                        return ch
        return None


# ===========================================================================
# 性能数据自动录取
# ===========================================================================
import time  # noqa: E402

from app.services import auto_record_service as ar  # noqa: E402
from app.ui.dialogs import auto_record as ad  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402


class TestLayerSeparation(unittest.TestCase):
    """分层架构：内核/领域/数据/基础设施/服务层不依赖 Qt；自动录取按层拆分。"""

    def test_lower_layers_have_no_qt_dependency(self):
        import ast as _ast
        for layer in ('core', 'domain', 'data', 'infrastructure', 'services'):
            layer_dir = os.path.join(ROOT, 'app', layer)
            for dirpath, _dirnames, filenames in os.walk(layer_dir):
                for name in sorted(filenames):
                    if not name.endswith('.py'):
                        continue
                    path = os.path.join(dirpath, name)
                    with open(path, encoding='utf-8') as f:
                        tree = _ast.parse(f.read(), filename=name)
                    for node in _ast.walk(tree):
                        if isinstance(node, _ast.Import):
                            for alias in node.names:
                                self.assertFalse(alias.name.startswith('PySide2'), path)
                                self.assertNotIn('backend_qt', alias.name, path)
                        elif isinstance(node, _ast.ImportFrom):
                            mod = node.module or ''
                            self.assertFalse(mod.startswith('PySide2'), path)
                            self.assertNotIn('backend_qt', mod, path)

    def test_auto_record_lives_in_layers(self):
        from app.domain import auto_record as domain_ar
        from app.services import auto_record_service as service_ar
        from app.ui.dialogs import auto_record as ui_ad
        # 领域层拥有纯模型/规则，服务层编排用例，表示层只依赖服务
        self.assertTrue(hasattr(domain_ar, 'AutoRecordOutcome'))
        self.assertIs(service_ar.run_auto_record, ar.run_auto_record)
        self.assertIs(service_ar.AutoRecordOutcome, domain_ar.AutoRecordOutcome)
        self.assertIs(ui_ad.AutoRecordDialog, ad.AutoRecordDialog)
        self.assertIs(ss.AutoRecordDialog, ui_ad.AutoRecordDialog)
        self.assertTrue(callable(service_ar.parse_record_docx))
        self.assertTrue(callable(service_ar.fill_record_docx))
        self.assertTrue(callable(service_ar.plot_curves))
        self.assertTrue(callable(ss.export_effective_values_csv))

    def test_ui_views_and_services_wired(self):
        self.assertIsInstance(self.win, ss.MainWindow)
        self.assertIsInstance(self.win.data_manager, ss.DataManager)
        self.assertIsInstance(self.win.plot_panel, ss.PlotView)
        self.assertIsInstance(self.win.param_panel, ss.ParameterTableView)

    def setUp(self):
        self.win = ss.SignalScapeMainWindow()

    def tearDown(self):
        try:
            self.win.close()
        except Exception:
            pass

AR_CTRL = os.path.join(FIXTURES, 'ctrl_sample.tdms')
AR_BENCH = os.path.join(FIXTURES, 'bench_sample.tdms')
AR_DOCX = os.path.join(FIXTURES, 'record_tables.docx')


def _wait_dialog_idle(dlg, timeout=30.0):
    """在离屏环境处理事件循环直到后台线程结束"""
    t0 = time.time()
    while dlg._busy and time.time() - t0 < timeout:
        _APP.processEvents()
        time.sleep(0.01)
    _APP.processEvents()
    return not dlg._busy


class TestAutoRecordEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = ar.parse_record_docx(AR_DOCX)

    def _row(self, table, quantity, sub_contains=None, skip=None):
        for r in table.rows:
            if r.quantity != quantity:
                continue
            if sub_contains is not None and sub_contains not in (r.sub or ''):
                continue
            if skip is not None and r.skip != skip:
                continue
            return r
        raise AssertionError('row not found: %s %s' % (quantity, sub_contains))

    def test_parse_modes_and_rows(self):
        self.assertEqual(len(self.tables), 4)
        modes = [t.mode for t in self.tables]
        self.assertEqual(modes, ['地面起动发动机', '地面提供辅助功率',
                                 '模拟空中提供应急功率', '模拟空中辅助起动发动机'])
        self.assertEqual([len(t.rows) for t in self.tables], [28, 26, 19, 23])
        self.assertEqual([t.doc_index for t in self.tables], [0, 1, 2, 3])
        # 子项 / 合并单元格
        t8 = self.tables[0]
        rpm_rows = [r for r in t8.rows if r.quantity == '转速']
        self.assertEqual([r.sub for r in rpm_rows], ['稳态', '载荷变动时'])
        self.assertEqual(len({r.seq for r in rpm_rows}), 1)
        # 实测 / 修正 变体与命名归一化
        flow_rows = [r for r in t8.rows if r.quantity == '引气流量']
        self.assertEqual([r.variant for r in flow_rows], ['实测', '修正'])
        self.assertEqual([r.skip for r in flow_rows], [False, True])
        self.assertTrue(all(r.is_bench for r in flow_rows))
        self.assertEqual(ar.normalize_param('环境压力 Pamb'), '环境压力')
        self.assertEqual(ar.normalize_param('滑油压力（绝压）'), '滑油压力')
        self.assertEqual(ar.normalize_param('起动电压（起动电流最大时）'), '起动电压')
        self.assertEqual(ar.normalize_param('稳态工作时控制器输入电压'), '控制器输入电压')
        self.assertEqual(ar.normalize_param('振动值（稳态）'), '振动')
        self.assertTrue(self._row(t8, '排气温度').is_time_quantity is False)
        self.assertTrue(self._row(t8, '起动时间').is_time_quantity)
        # 要求值解析
        self.assertEqual(self._row(t8, '引气压力', '修正').requirement.kind, 'bound')
        rpm_req = self._row(t8, '转速', '稳态').requirement
        self.assertEqual(rpm_req.kind, 'tol')
        self.assertTrue(rpm_req.numeric)
        note_req = self._row(t8, '引气压力', '实测').requirement
        self.assertFalse(note_req.numeric)
        self.assertEqual(self.tables[2].notes[0][:2], '注：')

    def test_estimate_intervals(self):
        self.assertEqual(ar.estimate_intervals(2000, 1000), (20.0, 40.0))
        self.assertEqual(ar.estimate_intervals(1000, 2000), (40.0, 20.0))
        self.assertEqual(ar.estimate_intervals(12383, 6688)[0], 20.0)

    def test_select_mode_by_filename(self):
        t = ar.select_mode_table(self.tables, None, '422Data.tdms',
                                 '[APSYD]功率放大型 冷气启动(环控引气.tdms')
        self.assertEqual(t.mode, '地面提供辅助功率')
        t2 = ar.select_mode_table(self.tables, None, '422Data.tdms',
                                  '冷气起动(最大引气.tdms')
        self.assertEqual(t2.mode, '地面起动发动机')
        self.assertEqual(ar.select_mode_table(self.tables, 2).mode,
                         '模拟空中提供应急功率')

    def test_run_synthetic_end_to_end(self):
        outcome = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1)
        try:
            self.assertTrue(outcome.ok, outcome.error)
            self.assertEqual(outcome.table.mode, '地面提供辅助功率')
            self.assertAlmostEqual(outcome.ctrl_ms, 20.0)
            self.assertAlmostEqual(outcome.bench_ms, 40.0)
            lr = outcome.load_result
            self.assertTrue(lr.ok, lr.message)
            self.assertAlmostEqual(lr.t0, 12.0, delta=0.06)
            self.assertAlmostEqual(lr.t1, 20.0, delta=0.06)
            self.assertAlmostEqual(lr.duration, 8.0, delta=0.06)
            self.assertEqual({c['quantity'] for c in lr.conditions},
                             {'环控引气流量', '环控引气压力', '驱动辅助发电机轴功率'})
            # 修正值行复用实测值行的通道
            row_pr = self._row(outcome.table, '环控引气压力', '修正')
            self.assertEqual(outcome.matches[row_pr.row_idx].channel.name, '孔板压力')
            row_pw = self._row(outcome.table, '驱动辅助发电机轴功率')
            self.assertEqual(outcome.matches[row_pw.row_idx].channel.name,
                             'IPU发电机输入轴功率')
            # 时间参数
            ts = outcome.time_signals
            self.assertAlmostEqual(ts.t_cmd, 2.0, delta=0.03)
            self.assertAlmostEqual(ts.t_98, 5.0, delta=0.03)
            row_start = self._row(outcome.table, '起动时间')
            self.assertEqual(outcome.values[row_start.row_idx], '3.00')
            row_coast = self._row(outcome.table, '余转时间')
            self.assertEqual(outcome.values[row_coast.row_idx], '2.97')
            # 起动电压取起动电流最大时刻的电压
            row_v = self._row(outcome.table, '起动电压')
            self.assertEqual(outcome.values[row_v.row_idx], '24.00')
            row_i = self._row(outcome.table, '起动电流')
            self.assertEqual(outcome.values[row_i.row_idx], '200.00')
            # 载荷时段内均值 / 最大值
            row_pw = self._row(outcome.table, '驱动辅助发电机轴功率')
            self.assertEqual(outcome.values[row_pw.row_idx], '40.00')
            row_f = self._row(outcome.table, '环控引气流量')
            self.assertEqual(outcome.values[row_f.row_idx], '2000.00')
            row_pr = self._row(outcome.table, '环控引气压力', '实测')
            self.assertEqual(outcome.values[row_pr.row_idx], '420.00')
            # 修正值行不填值
            self.assertNotIn(row_pr.row_idx + 1, outcome.values)
            self.assertNotIn(self._row(outcome.table, '环控引气压力', '修正').row_idx,
                             outcome.values)
            self.assertTrue(outcome.curves)
        finally:
            outcome.close()

    def test_reuse_sources_and_overrides(self):
        outcome = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1)
        try:
            ctrl_src = outcome.ctrl
            row_pw = self._row(outcome.table, '驱动辅助发电机轴功率')
            overrides = {row_pw.row_idx: '≥41'}
            o2 = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1,
                                    requirement_overrides=overrides,
                                    outcome=outcome)
            self.assertIs(o2, outcome)
            self.assertIs(o2.ctrl, ctrl_src)
            self.assertFalse(o2.load_result.ok)
            self.assertIn('未找到同时满足全部要求值', o2.load_result.message)
            self.assertTrue(o2.load_result.conditions)
            # 提高要求值使条件无法满足 -> 无载荷时段、无窗口相关数值
            self.assertEqual(o2.values.get(row_pw.row_idx), None)
            # 放宽后得到 8~22s
            overrides[row_pw.row_idx] = '≥20'
            o3 = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1,
                                    requirement_overrides=overrides,
                                    outcome=o2)
            self.assertTrue(o3.load_result.ok, o3.load_result.message)
            self.assertAlmostEqual(o3.load_result.t0, 10.0, delta=0.06)
            self.assertAlmostEqual(o3.load_result.t1, 22.0, delta=0.06)
        finally:
            outcome.close()

    def test_channel_override_and_unmatch(self):
        outcome = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1)
        try:
            row_f = self._row(outcome.table, '环控引气流量')
            # 手动改到 环境压力 通道（恒 100 < 1700），窗口应被破坏
            bench = outcome.bench
            target = [c for c in bench.channels if c.name == '环境压力'][0]
            o2 = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1,
                                    channel_overrides={row_f.row_idx: ('台架', target)},
                                    outcome=outcome)
            self.assertEqual(o2.matches[row_f.row_idx].channel.name, '环境压力')
            self.assertFalse(o2.load_result.ok)
            # 强制不匹配该行：该条件被跳过，其余条件仍可得窗口
            o3 = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1,
                                    channel_overrides={row_f.row_idx: None},
                                    outcome=o2)
            self.assertNotIn(row_f.row_idx, o3.matches)
            self.assertTrue(o3.load_result.ok, o3.load_result.message)
        finally:
            outcome.close()

    def test_fill_record_docx(self):
        outcome = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1)
        tmp = os.path.join(FIXTURES, '_tmp_filled.docx')
        try:
            ar.fill_record_docx(AR_DOCX, outcome.table, outcome.values, tmp)
            self.assertTrue(os.path.exists(tmp))
            from docx import Document
            doc = Document(tmp)
            tbl = doc.tables[outcome.table.doc_index]
            row_start = self._row(outcome.table, '起动时间')
            self.assertEqual(tbl.rows[row_start.row_idx].cells[
                outcome.table.value_col].text, '3.00')
            # 修正值行保持空白
            row_fix = self._row(outcome.table, '环控引气压力', '修正')
            self.assertEqual(tbl.rows[row_fix.row_idx].cells[
                outcome.table.value_col].text, '')
            # 表头与原模板保持一致
            self.assertEqual(doc.tables[0].cell(0, 1).text.strip(), '测试参数')
        finally:
            outcome.close()
            if os.path.exists(tmp):
                os.remove(tmp)

    def test_plot_curves(self):
        outcome = ar.run_auto_record(AR_CTRL, AR_BENCH, AR_DOCX, mode=1)
        try:
            fig = Figure(figsize=(5, 4), dpi=80)
            n = ar.plot_curves(fig, outcome.curves,
                               span=(outcome.load_result.t0, outcome.load_result.t1),
                               title='测试')
            self.assertGreater(n, 0)
            self.assertEqual(len(fig.axes), 1)
            ax = fig.axes[0]
            self.assertGreaterEqual(len(ax.lines), n)
            self.assertGreaterEqual(len(ax.patches), 1)  # axvspan 截取标注
            # 无曲线时也不报错
            fig2 = Figure(figsize=(4, 3), dpi=80)
            self.assertEqual(ar.plot_curves(fig2, [], span=None, title=''), 0)
        finally:
            outcome.close()

    def test_missing_file_reports_error(self):
        outcome = ar.run_auto_record('Z:/no_such_ctrl.tdms', AR_BENCH, AR_DOCX)
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.error)


class TestAutoRecordDialog(unittest.TestCase):
    def setUp(self):
        self.dlg = ad.AutoRecordDialog()
        self.dlg.set_path('ctrl', AR_CTRL)
        self.dlg.set_path('bench', AR_BENCH)
        self.dlg.set_path('docx', AR_DOCX)
        self.tmp_files = []

    def tearDown(self):
        try:
            self.dlg.close()
        except Exception:
            pass
        for p in self.tmp_files:
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

    def _find_widget_row(self, dlg, quantity, sub_contains=None, skip=False):
        for rid, info in dlg._row_widgets.items():
            row = info['row']
            if row.quantity != quantity or row.skip != skip:
                continue
            if sub_contains is not None and sub_contains not in (row.sub or ''):
                continue
            return rid, info
        raise AssertionError('row not found: %s' % quantity)

    def test_mode_combo_and_run(self):
        dlg = self.dlg
        self.assertEqual(dlg.cb_mode.count(), 5)  # 自动识别 + 4 张表
        self.assertIn('地面提供辅助功率', dlg.cb_mode.itemText(2))
        dlg.cb_mode.setCurrentIndex(2)  # 附表9 对应 parsed index 1 -> combo index 2
        dlg._request_run()
        self.assertTrue(_wait_dialog_idle(dlg))
        self.assertEqual(dlg.lbl_status.text()[:4], '计算完成')
        outcome = dlg._outcome
        self.assertTrue(outcome.ok, outcome.error)
        self.assertEqual(outcome.table.mode, '地面提供辅助功率')
        self.assertEqual(dlg.table.rowCount(), len(outcome.table.rows))
        self.assertEqual(dlg.table.columnCount(), 8)
        self.assertIn('12.00', dlg.lbl_window.text())
        self.assertIn('20.00', dlg.lbl_interval.text())
        rid, info = self._find_widget_row(dlg, '起动时间')
        self.assertEqual(info['value_item'].text(), '3.00')
        rid, info = self._find_widget_row(dlg, '驱动辅助发电机轴功率')
        self.assertEqual(info['value_item'].text(), '40.00')
        self.assertIn('IPU发电机输入轴功率', info['combo'].currentText())
        # 修正值行：显示提示且不填值
        rid, info = self._find_widget_row(dlg, '环控引气压力', '修正', skip=True)
        self.assertIn('修正值不填', info['value_item'].text())

    def test_requirement_edit_recomputes(self):
        dlg = self.dlg
        dlg.cb_mode.setCurrentIndex(2)
        dlg._request_run()
        self.assertTrue(_wait_dialog_idle(dlg))
        self.assertTrue(dlg._outcome.load_result.ok)
        rid, info = self._find_widget_row(dlg, '驱动辅助发电机轴功率')
        rid_pr, info_pr = self._find_widget_row(dlg, '环控引气压力', '实测')
        self.assertEqual(info_pr['value_item'].text(), '420.00')
        info['req_item'].setText('≥10')
        self.assertTrue(_wait_dialog_idle(dlg))
        lr = dlg._outcome.load_result
        self.assertTrue(lr.ok, lr.message)
        self.assertAlmostEqual(lr.t0, 10.0, delta=0.06)
        self.assertAlmostEqual(lr.t1, 22.0, delta=0.06)
        # 轴功率为“最大值”行：窗口内最大仍为 40.00
        self.assertEqual(info['value_item'].text(), '40.00')
        # 均值行随窗口变化更新（窗口右端 22.0s 处 孔板压力 350）
        self.assertEqual(info_pr['value_item'].text(), '419.77')

    def test_channel_combo_override(self):
        dlg = self.dlg
        dlg.cb_mode.setCurrentIndex(2)
        dlg._request_run()
        self.assertTrue(_wait_dialog_idle(dlg))
        rid, info = self._find_widget_row(dlg, '环控引气流量')
        combo = info['combo']
        target_idx = None
        for i in range(combo.count()):
            ci = combo.itemData(i)
            if ci is not None and getattr(ci, 'name', '') == '环境压力':
                target_idx = i
                break
        self.assertIsNotNone(target_idx)
        combo.setCurrentIndex(target_idx)
        self.assertTrue(_wait_dialog_idle(dlg))
        outcome = dlg._outcome
        self.assertEqual(outcome.matches[rid].channel.name, '环境压力')
        self.assertFalse(outcome.load_result.ok)
        self.assertIn('未找到', dlg.lbl_window.text())

    def test_fill_and_plot_export(self):
        dlg = self.dlg
        dlg.cb_mode.setCurrentIndex(2)
        dlg._request_run()
        self.assertTrue(_wait_dialog_idle(dlg))
        out_docx = os.path.join(FIXTURES, '_tmp_dialog_filled.docx')
        out_png = os.path.join(FIXTURES, '_tmp_dialog_plot.png')
        self.tmp_files.extend([out_docx, out_png])
        self.assertTrue(dlg.fill_to(out_docx))
        self.assertTrue(os.path.exists(out_docx))
        self.assertGreater(os.path.getsize(out_docx), 1000)
        self.assertFalse(dlg.fill_to(AR_DOCX))  # 不允许覆盖原模板
        self.assertTrue(dlg.save_plot_to(out_png))
        self.assertGreater(os.path.getsize(out_png), 1000)
        self.assertEqual(len(dlg._figure.axes), 1)
        # 回填后的文档能被重新解析且值写入正确
        tables = ar.parse_record_docx(out_docx)
        self.assertEqual(len(tables), 4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
