# SignalScape - 轻量可视化数据分析工具

专业 **NI TDMS** 数据可视化与分析工具，支持多文件加载、智能通道筛选、交互式绘图、区域统计分析及多格式数据导出，适用于航空发动机、动力系统等测试数据的快速分析与对比。

---

## 版本

当前版本：**0.1.17**（版本号规则见 `CHANGELOG.md`），显示在程序窗口标题中。

GUI 框架为 **PySide2 5.15+**（QtAgg 后端，QSS 样式表统一美化）。

---

## 功能特性

### 数据加载
- **单文件/批量加载** TDMS 与 Excel（`.xls`/`.xlsx`）数据文件，点击「打开数据文件」/「批量打开」，按扩展名自动分派到对应导入逻辑
- **TDMS 主备双方案容错**（自动尝试禁用内存映射重载）；**惰性加载策略**：导入时仅读取元数据（组/通道名称），数据在首次绘制时按需读取并缓存，大幅加快大文件导入速度
- **多文件对比**：跨文件通道叠加绘制，参数名自动带文件序号前缀（如 `文件1|通道名`）
- **卸载文件**：右键通道树中文件节点可单独卸载，释放内存
- **Excel 依赖**：`python-calamine`（单个库同时支持 `.xls`/`.xlsx`，替代 xlrd + openpyxl 双库）

### 智能通道筛选
- **参数名关键字过滤**：通过「导入选项」(`Ctrl+I`) 勾选自动排除含「故障/保留/预留/备用/空闲/删除」字样的参数（按名称过滤，不读取通道数据）；未勾选或未命中关键字的通道全部保留

### 交互式绘图
- **LTTB 智能降采样**：保持波形特征的降采样算法，万级数据点流畅渲染
- **百分比/实际值双模式**：默认百分比归一化便于波形对比，勾选「显示实际值」可创建独立右侧 Y 轴显示真实数值
- **十字光标**：实时跟踪鼠标位置，显示坐标标签
- **缩放与平移**：工具栏互斥缩放模式（横轴缩放 / 纵轴缩放 / 框选放大），鼠标左键拖拽按选中模式缩放；拖拽缩放后横纵坐标临时锁定，增删参数或调整曲线颜色/线型/线宽等重绘时保持锁定坐标；双击曲线区域取消缩放并恢复完整范围；滚轮 Y 轴缩放
- **红蓝竖直线分析**：可拖拽的竖直线，实时显示各通道瞬时值与有效值

### 统计分析
- **全局统计**：自动计算各通道最大值、最小值
- **区域统计**：红蓝竖直线之间的均值、最大值、最小值
- **有效值计算**：多种窗口方式（前后 1/3/5/10 秒平均值、瞬时值），红蓝竖直线两侧半透明阴影标注有效值窗口

### 数据导出
- **原始数据导出 CSV**：UTF-8（带 BOM，Excel 直接打开不乱码）；按采样间隔自动分组（不同采样间隔的通道组之间以空列分隔），含时间列与通道数值列，时间与数值保留 6 位小数
- **有效值导出 CSV**：导出红轴/蓝轴数值、有效值及数据录取线有效值；行名内嵌时刻（如 `红轴数值(2.000s)`、`数据录取1有效值(5.000s)`），多条录取线按时刻排序
- **格式化图表导出（保存图像）**：可设置坐标字体大小、图例文字大小（6~24）并实时预览，确定后保存为 PNG / JPG / PDF（300 DPI，自动裁剪留白，导出后恢复原字体与光标状态）；导出成功对话框提供「打开文件」按钮

### 性能数据自动录取
- **试验记录表自动回填**：选择控制器/台架 TDMS 与记录表 docx（附表 8~11 四种工作模式），自动匹配通道、求载荷满足时段并计算试验值，回填 docx「试验值」列并另存；支持修改要求值与手动校正通道映射后快速重算
- **使用步骤**：① 点击「性能数据自动录取」(Ctrl+R)；② 选择控制器 TDMS、台架 TDMS、试验记录表 docx，工作模式默认按文件名自动识别；③ 采样间隔默认自动估算（点数多的文件取 20ms，另一文件按点数反比估算以对齐总时长），也可手动填写；④ 点击「开始计算」，在结果表格中查看各行的匹配通道与试验值，可直接修改「要求值」或切换「匹配通道」自动重算；⑤ 点击「回填并另存 docx…」保存录取结果（不覆盖原模板），点击「保存曲线图…」导出带橙色截取时段标注的曲线图
- **载荷时段与曲线**：按引气流量、引气压力、驱动辅助发电机轴功率等要求值求最长连续满足时段，绘制带截取时段高亮的曲线图并导出 PNG
- 修正值行仅作载荷判据参考不填试验值；依赖 `python-docx`（读写记录表）
- 分层归属：自动录取领域规则位于 `app.domain.auto_record`（纯计算，无界面与文件格式依赖），用例编排位于 `app.services.auto_record_service`，docx/图表/CSV 适配位于 `app.infrastructure`，录取对话框位于 `app.ui.dialogs.auto_record`

### 易用性
- **现代 UI 界面**（PySide2 版）：QSS 样式表全局美化，清爽专业外观，按钮/对话框风格统一
- **使用教程**：内置完整教程（F1 或在菜单中打开），涵盖所有模块功能
- **快捷键支持**：主界面按钮均支持全局快捷键
- **状态栏提示**：实时显示操作状态、加载进度、缩放信息、通道数量等
- **防抖优化**：参数频繁变更时自动延迟重绘，避免卡顿

---

## 快捷键

| 功能 | 快捷键 |
|------|--------|
| 打开 TDMS 文件 | `Ctrl+O` |
| 批量打开 | `Ctrl+B` |
| 导入选项 | `Ctrl+I` |
| 有效值计算方式 | `Ctrl+E` |
| 性能数据自动录取 | `Ctrl+R` |
| 使用教程 | `F1` |

---

## 技术栈

| 组件 | 说明 |
|------|------|
| **Python** | 3.8+ |
| **PySide2** | Qt for Python 界面框架 |
| **Matplotlib** | 绘图引擎 |
| **NumPy** | 数值计算 |
| **nptdms** | NI TDMS 文件读取 |
| **python-calamine** | Excel（.xls/.xlsx）读取 |
| **python-docx** | 试验记录表 docx 读写（性能数据自动录取） |

---

## 快速开始

### 环境准备

```bash
pip install -r requirements.txt
# 或手动安装：
pip install pyside2 numpy matplotlib nptdms python-calamine
```

### 运行

```bash
python SignalScape.py
```

### 测试

```bash
python -m unittest discover -s tests -v
```

测试使用 `QT_QPA_PLATFORM=offscreen`，无需显示设备；样本文件由 `tests/make_fixtures.py` 生成。

---

## 打包发布

使用 PyInstaller 打包为独立可执行文件（需在已安装依赖的 conda 环境 `SignalScapePy38` 中执行）：

```bash
pyinstaller --clean --noconfirm SignalScape.spec
```

打包产物固定输出到 `output/SignalScape_v<版本号>/`（以软件名+版本号命名，文件夹自动区分不同版本；主界面标题中的软件名称与之保持一致）：

- **单文件版**：`output/SignalScape_v<版本号>/SignalScape_v<版本号>.exe`（单文件，便于分发，约 31 MB）
- **目录版**：`output/SignalScape_v<版本号>/SignalScape_v<版本号>/`（内含 `SignalScape_v<版本号>.exe` 与 `_internal/`，启动更快，约 41 MB，便于排查问题）

> spec 已做 TOC 级白名单瘦身（Qt 模块/插件白名单、裁剪未用字体/翻译/OpenSSL/开发文件），细节见 `SignalScape.spec` 头部注释。

---

## 使用流程

1. **加载数据**：点击「打开数据文件」(`Ctrl+O`) 或「批量打开」(`Ctrl+B`) 加载 `.tdms` / `.xls` / `.xlsx` 数据文件
2. **配置导入过滤**：按需在「导入选项」(`Ctrl+I`) 中勾选要在导入时跳过的参数关键字
3. **选择通道**：在左侧通道树中双击通道，将其加入下方参数表格
4. **绘制曲线**：勾选参数表格中的「绘制曲线」列，曲线立即在绘图区显示
5. **分析数据**：
   - 使用红蓝竖直线定位分析时刻
   - 拖拽框选放大区域，滚轮缩放 Y 轴
   - 在「有效值计算方式」(`Ctrl+E`) 中设置有效值窗口
6. **导出结果**：
   - 「导出数据」：导出原始数据 CSV（UTF-8 带 BOM，按采样间隔分组，时间与数值 6 位小数）
   - 「导出有效值」：导出参数表格中各通道的红/蓝轴数值与有效值、数据录取线有效值（行名内嵌时刻）
   - 「保存图像」：在保存设置中调整坐标/图例字体大小（实时预览），确定后保存为 PNG / JPG / PDF（300 DPI）
   - 「性能数据自动录取」(Ctrl+R)：选择控制器/台架 TDMS 与记录表 docx → 开始计算 → 在结果表格中按需修改要求值或匹配通道 → 回填并另存 docx / 保存带截取时段标注的曲线图

> 首次使用建议按 `F1` 或在菜单中打开使用教程，了解各模块详细功能。

---

## 项目结构

```
SignalScape/
├── SignalScape.py                  # 主程序启动入口（兼容导出层，保留原顶层符号）
├── app/
│   ├── version.py                  # 版本号单一数据源
│   ├── core/                       # 内核层：配置、日志、异常（与业务/界面无关）
│   │   ├── config.py               # Config 全局配置常量
│   │   ├── logging.py              # 日志/警告/UTF-8 环境初始化
│   │   └── errors.py               # 业务异常体系
│   ├── domain/                     # 领域层：纯业务规则与计算（不依赖 Qt/文件 I/O）
│   │   ├── analysis.py             # 有效值/区域统计/降采样/时间轴
│   │   ├── filtering.py            # 通道关键词过滤（导入选项）
│   │   └── auto_record/            # 性能数据自动录取领域包
│   │       ├── models.py           # 要求值/记录表/匹配结果/载荷/时序/结果模型
│   │       ├── constants.py        # 阈值与常量
│   │       ├── naming.py           # 名称归一化/模式标题/格式化
│   │       ├── timeline.py         # 时间轴/穿越时刻/采样间隔估算
│   │       ├── selection.py        # 工作模式与记录表选择
│   │       ├── matching.py         # 参数 → TDMS 通道启发式匹配
│   │       ├── load_window.py      # 载荷满足时段求解
│   │       ├── time_analysis.py    # 起动/自加速/余转时刻解析
│   │       └── calculation.py      # 试验值计算与曲线收集
│   ├── data/                       # 数据访问层
│   │   ├── tdms_loader.py          # TDMS 打开（主备双方案）与元数据索引
│   │   ├── excel_loader.py         # Excel 试验数据解析（calamine）
│   │   ├── tdms_source.py          # 自动录取专用按需读取数据源
│   │   └── data_manager.py         # DataManager：文件生命周期/LRU 缓存/筛选
│   ├── infrastructure/             # 基础设施层：格式适配
│   │   ├── csv_exporter.py         # 原始数据/有效值与录取线 CSV 导出
│   │   ├── figure_exporter.py      # 格式化图表保存（DPI/裁剪）
│   │   ├── chart_renderer.py       # 自动录取曲线渲染（截取时段高亮）
│   │   └── docx_record.py          # 试验记录表 docx 解析与“试验值”回填
│   ├── services/                   # 应用服务层：用例编排
│   │   ├── analysis_service.py     # 分析计算 facade
│   │   ├── export_service.py       # 数据/有效值/图表导出服务
│   │   └── auto_record_service.py  # 自动录取服务（解析→匹配→计算→回填/绘图）
│   └── ui/                         # 表示层：PySide2 + Matplotlib
│       ├── application.py          # QApplication 启动、DPI 与图标
│       ├── main_window.py          # 主窗口装配与交互
│       ├── theme.py                # 全局样式表、Matplotlib 中文配置
│       ├── bridge.py               # 跨线程信号桥
│       ├── controllers/            # 表示层控制器（异步加载进度编排）
│       ├── views/                  # 视图（PlotView、ParameterTableView）
│       ├── widgets/                # 冻结表、委托、弹出控件、悬停按钮等
│       └── dialogs/                # 各类对话框（含自动录取对话框）
├── SignalScape.spec                # PyInstaller 打包配置
├── requirements.txt                # 运行依赖
├── CHANGELOG.md                    # 更新日志与版本号规则
├── Dashboard.ico                   # 应用图标
├── README.md                       # 项目说明（本文件）
├── tests/                          # 自动化测试（unittest + 合成样本数据）
├── Data/                           # 测试数据文件（不随项目上传）
└── output/                         # 打包产物（按 SignalScape_v<版本号>/ 分目录）
```

---

## 核心设计

### 六层分层架构
依赖方向自外向内：`ui → services → domain/data/infrastructure → core`，下层不依赖上层。

| 层 | 目录 | 职责 |
|----|------|------|
| 内核层 | `app.core` | 配置常量、日志初始化、业务异常体系 |
| 领域层 | `app.domain` | 纯业务规则：有效值/统计/降采样、通道筛选，以及性能数据自动录取领域包 `auto_record/`（解析模型、匹配、载荷时段、时序计算） |
| 数据访问层 | `app.data` | `DataManager` 数据集仓库（文件生命周期、LRU 缓存、筛选应用）；TDMS/Excel 读取适配与自动录取数据源 |
| 基础设施层 | `app.infrastructure` | CSV 导出、Matplotlib 图表渲染/保存、docx 记录表解析与回填 |
| 应用服务层 | `app.services` | 用例编排：`AnalysisService`、`ExportService`、`AutoRecordService` |
| 表示层 | `app.ui` | PySide2 + Matplotlib 界面：`MainWindow`、`PlotView`/`ParameterTableView`、控件、对话框、控制器（异步加载编排）与主题 |

- **自动录取功能按层落地**：领域规则（`app.domain.auto_record` 下的 models/naming/timeline/selection/matching/load_window/time_analysis/calculation）→ 基础设施（`docx_record`、`chart_renderer`）→ 应用服务（`AutoRecordService` 编排解析、通道匹配、载荷计算、回填与绘图）→ 表示层（`AutoRecordDialog` 只依赖服务）。
- **数据格式化导出**：界面层收集参数行数据后调用 `ExportService`；CSV 分组与有效值/录取线格式在 `infrastructure.csv_exporter`，图表保存在 `infrastructure.figure_exporter`。
- **兼容入口**：根目录 `SignalScape.py` 作为主程序启动入口并继续导出原有顶层符号；自动录取功能已全部位于 `app` 目录（界面入口在 `app.ui.dialogs.auto_record`，用例服务在 `app.services.auto_record_service`），不再保留根目录转发文件。

### 惰性加载与缓存
`DataManager` 采用惰性加载策略——导入 TDMS 文件时只读取元数据（组/通道名称），不读取具体数据。通道数据在首次绘制时才通过 `get_channel_data()` 按需读取，并缓存到 `_data_cache`，后续访问直接命中缓存，避免重复读盘。

### 通道关键词过滤
仅保留一级关键词过滤：参数名含故障/保留/预留/备用/空闲/删除等字样时，在导入阶段即跳过（不读通道数据）。由「导入选项」中的 6 个开关控制；原「数据筛选设置」的通配符模式过滤已移除，`*_time`、`*_status`、`*_flag` 等通道不再被自动隐藏。

### 防抖重绘
参数频繁变化时（如批量勾选/取消勾选），通过防抖定时器延迟重绘，避免每次改动都触发全量重绘。窗口调整大小、搜索输入等高频操作同样采用防抖策略。

### 统一界面风格
PySide2 版本采用全局 QSS 样式表，主界面按钮与工具栏、弹出对话框按钮风格统一：
- 默认显示浅灰轮廓边框，鼠标悬浮时变为蓝底蓝字蓝边
- 弹出对话框按钮统一为浅灰风格（系统文件对话框由 Windows 绘制，不受影响）
- 对话框说明文字与选项之间以分隔线区分，提升可读性

---

## 开发环境

- Windows 10/11
- Python 3.8+
- 显示器：支持多显示器，自动定位到鼠标所在屏幕
- 高 DPI：支持高清适配

---

## 许可证

本项目仅供学习和内部使用。
