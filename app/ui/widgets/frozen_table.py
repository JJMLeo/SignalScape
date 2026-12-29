# -*- coding: utf-8 -*-
"""支持冻结左侧列的 QTableWidget。"""
from PySide2.QtCore import Qt
from PySide2.QtWidgets import QHeaderView, QTableView, QTableWidget


class FrozenTableWidget(QTableWidget):
    """冻结左侧 N 列，水平滚动时保持可见。

    冻结视图共享主表格的 model 和 selectionModel，
    自动同步垂直滚动、行高、选择状态。
    """

    def __init__(self, rows=0, columns=0, parent=None):
        super().__init__(rows, columns, parent)
        self._frozen_col_count = 0
        self._frozen_view = QTableView(self)
        self._frozen_view.setModel(self.model())
        self._frozen_view.setSelectionModel(self.selectionModel())
        self._frozen_view.setFocusPolicy(Qt.NoFocus)
        self._frozen_view.verticalHeader().hide()
        self._frozen_view.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self._frozen_view.setAlternatingRowColors(self.alternatingRowColors())
        self._frozen_view.setSelectionBehavior(self.selectionBehavior())
        self._frozen_view.setSelectionMode(self.selectionMode())
        self._frozen_view.hide()
        # 冻结视图不显示自身滚动条（滚动由主表同步）
        self._frozen_view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._frozen_view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # 同步垂直滚动（双向）
        self.verticalScrollBar().valueChanged.connect(
            self._frozen_view.verticalScrollBar().setValue)
        self._frozen_view.verticalScrollBar().valueChanged.connect(
            self.verticalScrollBar().setValue)

        # 同步行高
        self.verticalHeader().sectionResized.connect(self._on_row_resized)
        # 同步默认行高
        self._frozen_view.verticalHeader().setDefaultSectionSize(
            self.verticalHeader().defaultSectionSize())
        # 监听行插入，同步新行行高
        self.model().rowsInserted.connect(self._on_rows_inserted)

    # ---- 公共接口 ----

    def setFrozenColumnCount(self, count):
        """设置冻结的列数（0 = 不冻结）"""
        self._frozen_col_count = count
        if count > 0:
            self._update_frozen_columns()
            self._update_frozen_view_geometry()
            self._frozen_view.show()
        else:
            self._frozen_view.hide()

    def frozenColumnCount(self):
        return self._frozen_col_count

    def frozenView(self):
        """返回冻结视图，供外部设置右键菜单等"""
        return self._frozen_view

    # ---- 内部同步 ----

    def _update_frozen_columns(self):
        total = self.columnCount()
        for col in range(total):
            self._frozen_view.setColumnHidden(col, col >= self._frozen_col_count)
        for col in range(self._frozen_col_count):
            self._frozen_view.setColumnWidth(col, self.columnWidth(col))
        # 同步所有行高
        for row in range(self.rowCount()):
            self._frozen_view.setRowHeight(row, self.rowHeight(row))

    def _on_rows_inserted(self, _parent, first, last):
        """新行插入时同步行高"""
        for row in range(first, last + 1):
            self._frozen_view.setRowHeight(row, self.rowHeight(row))

    def _on_row_resized(self, row, _old, new_size):
        self._frozen_view.setRowHeight(row, new_size)

    def _update_frozen_view_geometry(self):
        if self._frozen_col_count == 0:
            return
        frozen_width = sum(self.columnWidth(c) for c in range(self._frozen_col_count))
        # 从 y=0 开始，覆盖表头 + 内容区域，使表头也冻结
        header_h = self.horizontalHeader().height() if self.horizontalHeader().isVisible() else 0
        # 冻结视图从垂直表头(行号列)右侧开始，避免覆盖行号
        vh_w = self.verticalHeader().width()
        self._frozen_view.setGeometry(
            vh_w, 0, frozen_width, header_h + self.viewport().height())
        # 同步表头高度
        self._frozen_view.horizontalHeader().setFixedHeight(header_h)

    # ---- 重写父类方法，保持冻结视图同步 ----

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_frozen_view_geometry()

    def setColumnWidth(self, col, width):
        super().setColumnWidth(col, width)
        if col < self._frozen_col_count:
            self._frozen_view.setColumnWidth(col, width)
            self._update_frozen_view_geometry()

    def setColumnHidden(self, col, hidden):
        super().setColumnHidden(col, hidden)
        if col < self._frozen_col_count:
            self._frozen_view.setColumnHidden(col, hidden)
            self._update_frozen_view_geometry()

    def setAlternatingRowColors(self, enable):
        super().setAlternatingRowColors(enable)
        self._frozen_view.setAlternatingRowColors(enable)

    def setDefaultRowHeight(self, height):
        """设置默认行高，同时同步到冻结视图"""
        self.verticalHeader().setDefaultSectionSize(height)
        self._frozen_view.verticalHeader().setDefaultSectionSize(height)

    def setSelectionBehavior(self, behavior):
        super().setSelectionBehavior(behavior)
        self._frozen_view.setSelectionBehavior(behavior)

    def setSelectionMode(self, mode):
        super().setSelectionMode(mode)
        self._frozen_view.setSelectionMode(mode)

    def setStyleSheet(self, sheet):
        super().setStyleSheet(sheet)
        # 冻结视图去掉圆角边框，表头与主表头无缝衔接
        self._frozen_view.setStyleSheet(
            "QTableView { border: none; border-radius: 0; }"
            "QHeaderView::section { border: none; }")
