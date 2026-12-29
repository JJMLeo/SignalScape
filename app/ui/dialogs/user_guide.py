# -*- coding: utf-8 -*-
"""内置使用教程对话框。"""
import re

from PySide2.QtCore import Qt
from PySide2.QtWidgets import (
    QDialog, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QTreeWidget,
    QTreeWidgetItem, QTextEdit, QPushButton, QFrame,
)


class UserGuideDialog(QDialog):
    """使用教程对话框——左侧目录树 + 右侧内容区 + 上下页导航"""

    GUIDE_SECTIONS = [
        ("快速入门", [
            "欢迎使用 SignalScape - 轻量可视化数据分析工具。",
            "【声明】本软件仅限内部使用，禁止对外分发与商业用途。",
            "",
            "本软件用于加载、筛选、绘制和分析 NI TDMS 格式及 Excel（.xls/.xlsx）试验数据文件，支持多文件对比、交互式绘图、统计分析及数据导出。",
            "",
            "基本工作流程：",
            "    1. 点击「打开数据文件」或「批量打开」加载数据文件（支持 TDMS / Excel）",
            "    2. 在左侧通道树中双击通道，将其加入下方参数表格",
            "    3. 勾选参数表格中的「绘制曲线」列即可在绘图区显示曲线",
            "    4. 使用红蓝竖直线、拖拽缩放、滚轮缩放等工具进行分析",
            "    5. 通过「导出数据」「保存图像」「导出有效值」输出结果",
            "    6. 若需按试验记录表自动录取试验值，点击「性能数据自动录取」(Ctrl+R)，",
            "       选择控制器 TDMS、台架 TDMS 与记录表 docx 后按向导完成计算、回填与曲线导出",
            "",
            "按钮快捷键（括号内为快捷键，全局生效）：",
            "    打开数据文件 (Ctrl+O)    批量打开 (Ctrl+B)    导入选项 (Ctrl+I)",
            "    有效值计算方式 (Ctrl+E)  性能数据自动录取 (Ctrl+R)  使用教程 (F1)",
        ]),
        ("数据文件加载", [
            "「打开数据文件」按钮",
            "    加载单个数据文件，支持 TDMS (.tdms) 与 Excel (.xls/.xlsx) 两种格式，",
            "    会根据所选文件的扩展名自动调用对应的导入逻辑。",
            "    若已有文件打开，会询问是「仅打开新文件」还是「添加新文件」。",
            "",
            "「批量打开」按钮",
            "    一次选择多个数据文件批量加载，带进度提示；同样支持 TDMS 与 Excel。",
            "",
            "Excel (.xls/.xlsx) 试验数据格式约定：",
            "    第1行 试验日期；第3行 变量编号；第4行 变量名称；第5行 参数单位；",
            "    第6行及以下为实测数据，第1列为采样时刻（HH:MM:SS），第2列起为各参数实测值。",
            "    读取 Excel 需安装 python-calamine（单个库同时支持 .xls/.xlsx）。",
            "",
            "TDMS 导入过程说明：",
            "    软件采用惰性加载策略——导入时只读取文件元数据（组/通道名称），不读取具体数据。",
            "    数据在首次绘制时才按需读取并缓存，从而加快大文件导入速度。",
            "",
            "若 TDMS 文件加载失败，软件会自动尝试诊断恢复加载方式（禁用内存映射），并弹出详细错误报告。",
        ]),
        ("导入选项", [
            "「导入选项」按钮",
            "    设置导入时自动跳过的参数名，减少无用参数，加快后续操作。",
            "",
            "参数名包含以下字样（按名称过滤，不读数据，速度最快）：",
            "    故障 / 保留 / 预留 / 备用 / 空闲 / 删除",
            "    勾选后，参数名含对应字样的通道在导入时即被排除，不显示在通道树中。",
            "",
            "修改导入选项后，若过滤选项有变化且有已加载文件，软件会询问是否重新加载以应用新规则。",
        ]),
        ("有效值计算方式", [
            "「有效值计算方式」按钮",
            "    设置红/蓝竖直线处的有效值计算窗口大小。",
            "",
            "可选方式：",
            "    · 前后10秒平均值（默认）：以竖直线为中心，取 ±10 秒内数据的均值",
            "    · 前后5秒平均值：±5 秒窗口均值",
            "    · 前后3秒平均值：±3 秒窗口均值",
            "    · 前后1秒平均值：±1 秒窗口均值",
            "    · 瞬时值：仅取竖直线所在时刻的单点值",
            "",
            "有效值会显示在参数表格的「红轴有效值」「蓝轴有效值」列，并可通过「导出有效值」按钮导出 CSV。",
            "",
            "显示有效值阴影：",
            "    勾选后，红蓝竖直线两侧会显示半透明阴影区域，宽度等于有效值计算窗口。",
        ]),
        ("通道树与搜索", [
            "左侧通道树",
            "    以「文件 → 组 → 通道」三级结构展示所有已加载的通道。",
            "    · 双击文件/组节点：展开或折叠",
            "    · 双击通道节点：将其加入下方参数表格",
            "    · 右键文件节点：可卸载该文件",
            "",
            "搜索框",
            "    在搜索框输入关键字（不区分大小写），实时过滤通道树。",
            "    匹配范围包括文件名、组名、通道名。清空搜索框可恢复完整树结构。",
        ]),
        ("参数表格", [
            "下方参数表格——管理待绘制的通道及其样式",
            "",
            "可编辑列（采样间隔/绘制曲线/显示实际值/曲线颜色/曲线线型/线宽/图例名称）：",
            "    直接点击对应单元格即可编辑，修改后自动重绘。",
            "",
            "各列说明：",
            "    · 参数名称：显示通道名（多文件时带文件序号前缀）",
            "    · 采样间隔(ms)：决定 X 轴时间轴的计算，修改某通道会联动同文件所有通道",
            "    · 绘制曲线：勾选则在绘图区显示该通道曲线",
            "    · 显示实际值：勾选则为该通道创建独立右侧 Y 轴",
            "    · 曲线颜色：点击弹出调色板选择",
            "    · 曲线线型：点击弹出线型预览选择",
            "    · 线宽：下拉选择 0.5 ~ 3.0",
            "",
            "右键菜单：",
            "    · 置顶图层：将该通道曲线绘制在最上层",
            "    · 取消绘制：从表格中移除该通道",
        ]),
        ("绘图与交互", [
            "绘图区——Matplotlib 交互式图表",
            "",
            "显示模式：",
            "    · 百分比模式（默认）：所有通道归一化到 0~100%，便于对比波形",
            "    · 实际值模式：当有通道勾选「显示实际值」时自动切换",
            "",
            "鼠标交互：",
            "    · 移动鼠标：显示十字光标及坐标标签",
            "    · 拖拽缩放：先在工具栏选择互斥缩放模式：",
            "        - 横轴缩放：左键横向拖拽，按框选时间范围缩放横轴",
            "        - 纵轴缩放：左键纵向拖拽，按框选数值范围缩放纵轴",
            "        - 框选放大：左键拖出矩形，同时缩放横轴与纵轴",
            "    · 缩放锁定：拖拽缩放后横纵坐标临时锁定，增删参数或调整曲线颜色/线型/线宽等",
            "      重绘曲线时保持锁定坐标不变",
            "    · 双击：取消坐标轴缩放并解除锁定，恢复完整数据范围",
            "    · 滚轮：以鼠标位置为中心缩放 Y 轴",
            "",
            "竖直线工具：",
            "    勾选「红色」「蓝色」复选框显示竖直线，可直接拖拽移动。",
            "",
            "数据录取线：",
            "    点击「数据录取」在绘图区添加紫色竖直线（可拖动），点击「删除录取线」",
            "    可删除最后添加的一条数据录取线（可连续点击删除多条）。",
        ]),
        ("数据导出", [
            "绘图区工具栏提供三个导出按钮：",
            "",
            "「导出数据」",
            "    将当前绘制通道的原始数据导出为 CSV（UTF-8 带 BOM，可直接用 Excel 打开不乱码）。",
            "    导出格式按采样间隔自动分组：同组列出时间列与该组通道列，不同采样间隔的通道组之间",
            "    以空列分隔；时间与数值均保留 6 位小数（时间单位由采样间隔换算为秒）。",
            "    操作步骤：绘制曲线 → 点击「导出数据」→ 选择保存路径 → 提示成功后点「打开文件」查看。",
            "",
            "「导出有效值」",
            "    将参数表格中各通道的红轴数值、蓝轴数值、有效值及数据录取线有效值导出为 CSV。",
            "    行名内嵌对应时刻（如“红轴数值(2.000s)”“数据录取1有效值(5.000s)”），多条数据录取线",
            "    按时刻先后排序；需先显示红色/蓝色竖直线或添加数据录取线，否则提示无法导出。",
            "",
            "「保存图像」（格式化图表导出）",
            "    可设置「坐标字体大小」「图例文字大小」（6~24），修改时绘图区实时预览；",
            "    点击「确定」后隐藏十字光标并按设置重绘，再选择保存类型 PNG / JPG / PDF。",
            "    图像以 300 DPI 高清导出并自动裁剪留白；导出完成后自动恢复原字体与光标状态。",
            "    导出成功对话框提供「打开文件」按钮，可直接用系统默认程序查看结果文件。",
        ]),
        ("性能数据自动录取", [
            "「性能数据自动录取」按钮 (Ctrl+R)",
            "    根据试验记录表（附表 8~11 四种工作模式）自动从控制器与台架 TDMS 中录取试验值，",
            "    回填到记录表 docx 的「试验值」列，并绘制带截取时段标注的曲线图。",
            "",
            "操作步骤：",
            "    1. 选择「控制器数据」「台架数据」两个 TDMS 文件及「记录表格」docx；",
            "    2. 「工作模式」默认按文件名关键词自动识别，也可手动指定记录表；",
            "    3. 采样间隔默认自动估算：点数多的文件取 20ms，另一文件按点数反比估算，",
            "       使两文件覆盖相同时长；也可取消勾选后手工填写；",
            "    4. 点击「开始计算」，在后台读取数据并自动匹配通道、求载荷满足时段、计算试验值；",
            "    5. 结果表格中可直接修改「要求值」或「匹配通道」，修改后自动复用已打开的数据源重算；",
            "    6. 点击「回填并另存 docx…」保存录取后的记录表（不覆盖原模板），",
            "       「保存曲线图…」导出带橙色截取时段标注的曲线图。",
            "",
            "计算口径：",
            "    · 备注含「台架」的行只在台架数据中匹配通道，其余在控制器数据中匹配；",
            "    · 载荷满足时段：取引气流量 / 环控引气流量 / 引气压力 / 环控引气压力 /",
            "      驱动辅助发电机轴功率中数值要求值的交集，选最长连续满足时段；",
            "    · 阶段行（如起动阶段、提供辅助功率阶段）在该阶段或载荷时段内求均值/最大值；",
            "    · 起动时间 = 起动命令上升沿至转速 98% 时刻；自加速时间 = 转速 55%→98%；",
            "      余转时间 = 最后一个 ≥99% 时刻至转速降到 0%；",
            "    · 「起动电压（起动电流最大时）」取起动阶段内起动电流峰值时刻的起动电压；",
            "    · 带有「修正值」子项的行只作为载荷判据参考，不填写试验值。",
        ]),
        ("状态栏", [
            "窗口底部状态栏显示当前操作状态，如加载进度、缩放信息、通道数量等。",
            "    缩放时会显示当前范围、时长、缩放比例及可见数据点数。",
        ]),
        ("快捷操作技巧", [
            "1. 快速分析某时刻值：勾选红色竖直线，拖到目标位置，参数表格「红轴数值」列即显示各通道瞬时值。",
            "",
            "2. 对比区域统计：同时勾选红蓝竖直线，拖到区间两端，「区域均值/最大/最小」列自动计算。",
            "",
            "3. 多文件对比：批量打开多个文件后，参数名会带文件序号前缀。",
            "",
            "4. 加快导入：在「导入选项」中勾选更多关键词过滤项，可减少无用参数显示。",
            "",
            "5. 卸载文件：在通道树中右键文件节点选择「卸载文件」，可释放内存。",
            "",
            "6. 采样间隔联动：修改某通道的采样间隔，同文件的所有通道会同步更新。",
        ]),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setWindowTitle("SignalScape 使用教程")
        self.resize(900, 640)
        self._current_index = 0
        self._closing = False
        self._create_ui()
        self._select_section(0)

    def _create_ui(self):
        central = QWidget(self)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # 左侧目录
        left_panel = QWidget()
        left_panel.setStyleSheet("background-color: #f8f9fb;")
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(12, 12, 8, 12)

        title = QLabel("  目  录")
        title.setStyleSheet("font-size: 14px; font-weight: bold; color: #3c5a8c; padding: 4px;")
        left_layout.addWidget(title)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setStyleSheet("""
            QTreeWidget { background-color: transparent; border: none; }
        """)
        for section_title, _ in self.GUIDE_SECTIONS:
            child = QTreeWidgetItem([section_title])
            self.tree.addTopLevelItem(child)
        self.tree.expandAll()
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.tree.itemClicked.connect(self._on_tree_select)
        left_layout.addWidget(self.tree)

        # 右侧内容
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(16, 12, 12, 12)

        self.title_label = QLabel("")
        self.title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #28466e;")
        right_layout.addWidget(self.title_label)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #e0e4ea; max-height: 1px;")
        right_layout.addWidget(line)

        self.content_ctrl = QTextEdit()
        self.content_ctrl.setReadOnly(True)
        self.content_ctrl.setStyleSheet("""
            QTextEdit { background-color: #ffffff; border: none; font-size: 13px; }
        """)
        right_layout.addWidget(self.content_ctrl)

        # 导航按钮
        nav_layout = QHBoxLayout()
        self.prev_btn = QPushButton("◀ 上一页")
        self.prev_btn.setObjectName("secondary")
        self.next_btn = QPushButton("下一页 ▶")
        self.next_btn.setObjectName("secondary")
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("secondary")
        nav_layout.addWidget(self.prev_btn)
        nav_layout.addWidget(self.next_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(close_btn)
        right_layout.addLayout(nav_layout)

        self.prev_btn.clicked.connect(lambda checked: self._navigate(-1))
        self.next_btn.clicked.connect(lambda checked: self._navigate(1))
        close_btn.clicked.connect(lambda checked: self.accept())

        main_layout.addWidget(left_panel, 1)
        main_layout.addWidget(right_panel, 3)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(central)

    def _on_tree_select(self, item):
        if self._closing:
            return
        for i in range(self.tree.topLevelItemCount()):
            if self.tree.topLevelItem(i) is item:
                self._select_section(i)
                return

    def _navigate(self, delta):
        new_idx = self._current_index + delta
        if 0 <= new_idx < len(self.GUIDE_SECTIONS):
            self._select_section(new_idx)

    def _select_section(self, index):
        self._current_index = index
        title, lines = self.GUIDE_SECTIONS[index]
        self.title_label.setText(title)

        # 渲染内容为 HTML，支持 **粗体**
        html_parts = []
        for line in lines:
            if line == "":
                html_parts.append("<br>")
            else:
                # 转义 HTML 特殊字符
                escaped = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                # 处理 **粗体**
                escaped = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', escaped)
                # 空格缩进
                escaped = escaped.replace("    ", "&nbsp;&nbsp;&nbsp;&nbsp;")
                html_parts.append(escaped + "<br>")
        self.content_ctrl.setHtml("<div style='font-family: \"Segoe UI\", \"DejaVu Sans\", \"Microsoft YaHei\", \"SimHei\", sans-serif; font-size: 13px; color: #2d3436; line-height: 1.6;'>" + "".join(html_parts) + "</div>")

        # 同步树选中
        if not self._closing:
            if 0 <= index < self.tree.topLevelItemCount():
                self.tree.setCurrentItem(self.tree.topLevelItem(index))

        self.prev_btn.setEnabled(index > 0)
        self.next_btn.setEnabled(index < len(self.GUIDE_SECTIONS) - 1)
