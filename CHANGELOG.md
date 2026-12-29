# 更新日志

版本号规则：`一级.二级.三级`
- 一级(MAJOR)：按时设置，当前为 0
- 二级(MINOR)：每次 git 推送 +1（推送时三级归 0）
- 三级(PATCH)：自上次推送以来的每次代码修改 +1

## 0.1.17（本次）

### 移除未使用的「数据筛选设置」通配符过滤功能
- 删除「数据筛选设置」入口：主界面工具栏按钮与 `Ctrl+F` 快捷键、`_on_filter_settings` 方法、`FilterConfigDialog` 对话框及其包导出；同步更新内置使用教程、README 与根导出层
- 删除通配符过滤实现：移除 `DataManager.filter_enabled` / `exclude_patterns`、`domain.filtering` 中的 `match_wildcard` / `DEFAULT_EXCLUDE_PATTERNS` 与通配符匹配分支；`should_exclude_channel` 仅保留「导入选项」关键词过滤（故障/保留/预留/备用/空闲/删除）
- 行为变化：不再默认隐藏 `*_time`、`*_status`、`*_flag` 等通道，此类通道导入后正常显示在通道树中，由用户按需选择绘制
- 测试同步更新关键词过滤断言并新增筛选设置入口已移除的回归检查，全量 69 项测试通过

## 0.1.16

### 绘图拖拽缩放升级、坐标轴临时锁定与清理根目录转发文件
- 绘图工具栏新增互斥缩放模式按钮：「横轴缩放」「纵轴缩放」「框选放大」，点击切换后鼠标左键拖拽按选中模式缩放（横轴按时间范围、纵轴按数值范围、框选同时缩放横纵轴）；替代原 SpanSelector 横向选区实现，并保留拖拽预览矩形
- 坐标轴临时锁定：拖拽缩放（或旧接口 `_on_span_select`）后记录当前横纵坐标范围（含右侧实际值 Y 轴），在锁定期间增删绘图参数、调整曲线颜色/线型/线宽等触发重绘时保持锁定坐标不变；下一次拖拽会更新锁定范围，双击曲线区域取消缩放并解除锁定、恢复完整数据范围；打开新文件/重新加载时自动解除锁定
- 滚轮缩放后若已处于锁定状态则同步更新锁定范围；窗口时长修改同步更新锁定横轴范围
- 删除根目录 `autorecord.py` / `autorecord_dialog.py` 兼容转发文件（自动录取实现已全部位于 `app.domain.auto_record` / `app.services.auto_record_service` / `app.ui.dialogs.auto_record`），同步更新 README 结构与内置教程
- 测试新增缩放模式按钮互斥、横/纵/框选拖拽缩放、重绘保持锁定坐标、双击复位解锁用例，全量 68 项测试通过

## 0.1.15

### 数据录取线删除入口与有效值设置故障修复
- 数据录取竖直线新增删除入口：绘图工具栏新增「删除录取线」按钮（位于「数据录取」右侧），可连续点击删除最后添加的数据录取线；新增 `PlotView.remove_record_line(index=-1)` 支持按索引删除并同步刷新录取线标注
- 修复有效值计算方式与有效值阴影设置无效的故障：`MainWindow` 缺少 `QDialog` 导入，导致点击「有效值计算方式」确定后触发 `NameError: name 'QDialog' is not defined`，计算方式与阴影设置均未写入/刷新；补齐 `QDialog` 导入后，计算方式、有效值窗口、阴影开关及红蓝线标注均正常生效（同时修复「导入选项」应用的同类问题）

## 0.1.14

### 主程序更名
- 主程序文件由 `SignalScape_pyside.py` 重命名为 `SignalScape.py`，打包配置由 `SignalScape_pyside.spec` 重命名为 `SignalScape.spec`
- 同步更新打包入口与命令（`pyinstaller --clean --noconfirm SignalScape.spec`）、测试导入（`import SignalScape`）、SPEC 说明及 README 中的运行/目录说明

## 0.1.13

### 六层分层架构重构（内核/领域/数据/基础设施/服务/表示）
- 将原先简单的 `app.backend` / `app.frontend` 两层结构重构为依赖方向明确的六层架构：`app.core`（配置/日志/异常）、`app.domain`（纯业务规则）、`app.data`（数据访问与仓库）、`app.infrastructure`（文件格式适配）、`app.services`（用例编排）、`app.ui`（PySide2 表示层）；删除旧 `app.backend` / `app.frontend` 包
- 自动录取领域包拆分（`app.domain.auto_record`）：将原 1451 行 `auto_record.py` 拆为 `models` / `constants` / `naming` / `timeline` / `selection` / `matching` / `load_window` / `time_analysis` / `calculation`；docx 解析与回填迁至 `app.infrastructure.docx_record`，曲线渲染迁至 `app.infrastructure.chart_renderer`，TDMS 数据源迁至 `app.data.tdms_source`，用例编排迁至 `app.services.auto_record_service.AutoRecordService`
- 数据访问层拆分：`DataManager` 只负责文件生命周期/缓存/筛选，TDMS 打开与元数据索引委托 `app.data.tdms_loader`，Excel 解析委托 `app.data.excel_loader`，筛选规则委托 `app.domain.filtering`（`DataManager` 原有公开接口保持兼容）
- 导出与图表适配下沉到 `app.infrastructure.csv_exporter` / `figure_exporter`；应用服务层新增 `AnalysisService`、`ExportService`、`AutoRecordService`，界面层（`PlotView`、`ParameterTableView`、`AutoRecordDialog`）只通过服务层调用业务能力
- 表示层重组为 `app.ui`：`main_window.MainWindow`、`views/`（`PlotView`、`ParameterTableView`）、`controllers/loading_controller.py`、`widgets/`、`dialogs/`、`theme.py`、`bridge.py`、`application.py`；保留 `SignalScapeMainWindow`/`MatplotlibPlotPanel`/`ParameterGridPanel` 等旧名兼容别名
- 根目录兼容层同步：`SignalScape.py` 继续导出旧顶层符号；`autorecord.py` / `autorecord_dialog.py` 转发至新模块
- 测试更新分层校验（core/domain/data/infrastructure/services 不得导入 PySide2）并新增视图/服务装配断言，全量 63 项测试通过

## 0.1.12

### 软件名称调整
- 软件显示名称由「TDMS数据可视化工具」改为「轻量可视化数据分析工具」：主窗口标题统一为 `SignalScape_v<版本号> - 轻量可视化数据分析工具`，内置使用教程欢迎语与 README 标题同步更新
- 测试补充窗口标题中的新软件名称断言

## 0.1.11

### 前后端分层重构与数据格式化/录取功能整合
- 新增 `app` 分层包：`app.backend` 为纯数据/算法层（不依赖 PySide2/Qt，可独立导入测试与脚本复用），`app.frontend` 为 PySide2 + Matplotlib 界面层；`app.version` 作为版本号单一数据源
- 拆分原 `SignalScape.py` 单体：后端拆分出 `config.py` / `data_manager.py` / `analysis.py` / `export.py` / `auto_record.py`；前端拆分出 `theme.py` / `bridge.py` / `loading.py` / `plot_panel.py` / `main_window.py` / `widgets/` / `dialogs/` / `app.py`
- 数据格式化与录取功能融入新架构：
  - 导出逻辑下沉后端：`export_data_csv`（按采样间隔分组、UTF-8 BOM、6 位小数）、`export_effective_values_csv`（红/蓝轴、数据录取线按时刻排序、行名内嵌时刻）、`save_figure`（300 DPI 格式化图表保存）
  - 有效值与统计计算下沉后端：`calc_effective_value`、`get_region_statistics`、`get_original_value`、`downsample`、`make_time_axis`、`extract_simple_name`
  - 性能数据自动录取引擎迁移到 `app.backend.auto_record`，界面迁移到 `app.frontend.dialogs.auto_record`；根目录 `autorecord.py` / `autorecord_dialog.py` 保留为兼容转发入口
  - 异步加载进度编排从 `DataManager` 移到前端 `app.frontend.loading`，后端不再触碰任何 Qt 组件
- 根目录 `SignalScape.py` 精简为启动入口与兼容导出层（保留原有顶层符号导出，历史脚本与测试导入方式不变）；`SignalScape.spec` 改为从 `app/version.py` 读取版本号
- 测试新增前后端分层校验（后端无 Qt 依赖、自动录取引擎/界面的模块归属），全量 62 项测试通过

## 0.1.10

### 打包命名与输出目录规范
- 打包产物统一命名为「软件名_v版本号」：`SignalScape_v<版本号>.exe`（单文件版）与 `SignalScape_v<版本号>/`（目录版文件夹，内含同名 exe 与 `_internal/`）
- 主界面标题与 `app.setApplicationName` 中的软件名称同步改为 `SignalScape_v<版本号>`（新增 `APP_FULL_NAME`），与打包文件名/文件夹名完全一致
- 打包产物固定输出到 `output/SignalScape_v<版本号>/`（spec 内通过读取主程序版本常量计算名称，并覆盖 distpath 到 output 对应版本文件夹），不再输出到 `dist/`
- 文档同步更新打包命令与产物路径说明

## 0.1.9

### 使用说明完善与导出功能测试
- 软件内置使用教程补全「数据导出」章节：说明导出数据 CSV（UTF-8 BOM、按采样间隔分组、数值 6 位小数）、导出有效值 CSV（红/蓝轴数值与有效值、数据录取线按时刻排序、行名内嵌时刻）、保存图像/格式化图表导出（坐标与图例字体 6~24 实时预览、300 DPI、PNG/JPG/PDF、导出后恢复原字体与光标状态、成功提示可「打开文件」）
- 使用教程「快速入门」补充第 6 步（Ctrl+R 性能数据自动录取）入口说明；README 补充数据导出格式说明与性能数据自动录取操作步骤
- 新增主程序导出与格式化图表自动化测试：CSV 格式与 BOM、多采样间隔分组、有效值/录取线 CSV、SaveImageDialog 字体实时预览、PNG/JPG/PDF 实际保存与字体/状态恢复

## 0.1.8

### 打包瘦身（参考 build_app_main.spec 的 TOC 级白名单裁剪）
- 重写 `SignalScape.spec`：不再全量 `collect_submodules/collect_data_files('PySide2')`，只保留 `QtCore/QtGui/QtWidgets` 三模块及其硬依赖 `Qt5Core/Qt5Gui/Qt5Widgets/Qt5Qml/Qt5Network`；剔除 `icudtl.dat`（10 MB）、`.pyi` 存根（4 MB）、翻译（4.9 MB）、include 头文件、designer/linguist 等工具 exe
- Qt 插件白名单：`platforms/qwindows`、`imageformats(gif/ico/jpeg)`、`styles`；裁掉 ANGLE/软件 OpenGL 及其他未用 Qt 组件
- 剔除离线软件不需要的 ssl/hashlib(OpenSSL) 栈、tkinter 运行库；`PYZ` 开启压缩，保留 UPX
- matplotlib 只保留 `DejaVuSans.ttf` / `DejaVuSans-Bold.ttf`，去掉 STIX/CM/其他字体、afm/pdfcorefonts、sample_data；lxml 只保留 `etree`/`_elementpath`；docx 去掉 `default-docx-template`；PIL 去掉 WebP/ImageCms 可选插件；PySide2 运行库去重
- 补回动态/运行期必需项：`matplotlib.backends.backend_pdf`（PDF 导出）、`numpy.core._multiarray_tests`、`secrets`、`nptdms` 的 dist-info（importlib.metadata 版本查询）、conda `Library/bin` 原生库（freetype/jpeg/tiff/openjp2/webp 等）
- 实测：onedir 78.8 MB → 41.2 MB，onefile 47.4 MB → 31.2 MB；冻结自检通过（PNG/JPG/PDF 导出、TDMS/Excel 读取、docx 解析回填、自动录取对话框）
- 文档打包命令更新为 `pyinstaller --clean --noconfirm SignalScape.spec`

## 0.1.7

### 新功能：性能数据自动录取
- 主界面新增「性能数据自动录取」（`Ctrl+R`）入口与 `autorecord_dialog.py` 对话框：选择控制器 TDMS、台架 TDMS 与试验记录表 docx（附表 8~11 四种工作模式），自动解析记录表、匹配通道、求载荷满足时段、计算试验值并回填 docx
- 新增核心模块 `autorecord.py`（无界面依赖）：记录表解析（兼容合并单元格/子项列）、要求值文本解析（范围/公差/上下界/单值）、采样间隔估算（密文件 20ms、另一文件按点数反比对齐总时长）、按备注分源匹配通道（提示名+死通道惩罚+要求值吻合度）、载荷满足时段交集求最长连续段、起动/自加速/余转时间与「起动电流最大时的起动电压」计算、曲线绘制（含截取时段高亮）
- 界面支持后台线程计算；结果表格可直接修改要求值或手动指定通道映射，修改后复用已打开的数据源快速重算；可「回填并另存 docx…」（禁止覆盖原模板）与「保存曲线图…」
- 修正值行不填写试验值，但其数值要求值参与载荷时段判定，通道自动复用对应实测值行
- 打包配置：`SignalScape.spec` 取消排除 `lxml`，收集 `python-docx` 子模块与默认模板数据文件；`requirements.txt` 增加 `python-docx>=1.0`
- 使用教程新增「性能数据自动录取」章节；测试新增合成样本（`ctrl_sample.tdms` / `bench_sample.tdms` / `record_tables.docx`）及引擎/界面用例

## 0.1.4

### 正确性修复
- Excel 加载不再在工作线程中直接弹 `QMessageBox`（跨线程创建 QWidget 会导致随机崩溃），改为消息收集后回主线程展示
- 「导入选项 → 重新加载」修复：此前只走 TDMS 分支，已导入的 Excel 文件会被静默丢弃；现在统一按扩展名分派
- 空通道绘制不再抛 `ValueError`（`np.min` 空数组崩溃）
- Excel 时间轴跨零点（23:59:59 → 00:00:01）不再出现负时间；时间文本解析增加 `$` 锚定并支持小数秒
- 修复 LTTB 降采样中空切片产生 NaN 导致的静默失真

### 性能优化
- 红/蓝竖直线拖拽：鼠标事件只重画线，参数表格统计合并到定时器（80ms）/鼠标释放时刷新
- 数据录取线：最近采样点查找由整数组 `argmin` 改为二分查找（`searchsorted`），有效值窗口用切片代替布尔掩码
- 一次 `plot()` 由两次全量 `canvas.draw()` 合并为一次
- LTTB 降采样结果按数据缓存，重绘不再重复计算
- 时间轴按 (点数, 采样间隔) 缓存，避免每次重绘新建大数组
- Excel 导入：时间列只解析一次（原先每列重扫一遍，O(行×列)）

### 内存与稳定性
- 通道数据缓存改为 LRU（默认 256 条），防止长时间浏览后内存无限膨胀；Excel 数据独立存放不参与淘汰
- 卸载/清除/关闭窗口时显式关闭 TDMS 文件句柄（Windows 上不再占用文件）
- 主窗口新增 `closeEvent`：停止定时器、标记取消加载并释放资源
- Y 轴自动缩放统一使用全量数据口径（原先主轴用降采样数据、右轴用全量数据）
- NaN/inf 数据在极值计算前剔除

### 行为调整
- 「显示实际值」改为逐通道生效：勾选的通道走右侧实际值轴，其余通道始终保持百分比归一化（原先任一勾选会让全部曲线切换量纲）
- Y 轴/横轴缩放、复原后数据录取线标注同步重新定位

### 工程化
- 引入 `logging`（NullHandler 默认静默），异常不再静默吞掉
- 全局 `warnings.filterwarnings("ignore")` 改为选择性过滤，保留 `RuntimeWarning`
- `Config` 集中算法阈值/字号/防抖间隔等常量
- 颜色/线型/线宽三个弹窗抽象为公共逻辑
- PyInstaller spec 图标改用相对路径（`SPEC` 推导），换机不再失效
- DPI 初始化按平台判断（非 Windows 不再直接调 `ctypes.windll`）
- 新增自动化测试（`tests/`，`python -m unittest discover -s tests`）
- 移除 wxPython 旧版（`SignalScape.py` / `SignalScape.spec`），后续仅维护 PySide2 版本；新增 `requirements.txt`

## 0.1.6

- 数据录取线导出的有效值行名内嵌采样时刻（如 `数据录取1有效值(3.456s)`），与红/蓝轴格式一致，便于追溯

## 0.1.5

- 导出成功对话框（导出数据 / 导出有效值 / 保存图像）新增「打开文件」按钮，点击后用系统默认程序直接查看刚导出的文件

## 0.1.3

- 数据录取线的数值标注只显示两位小数（CSV 导出仍保留 6 位精度）

## 0.1.1

- 标题栏显示版本号；Excel 读取迁移到 python-calamine 单库；PyInstaller 打包精简（单文件 44 MB）并修复冻结版 PIL 依赖
