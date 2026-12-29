# -*- mode: python ; coding: utf-8 -*-

# ============================================================
# SignalScape (PySide2 版本) - PyInstaller 打包配置（瘦身版）
# 打包命令（在项目根目录执行，需激活 SignalScapePy38 环境）:
#     pyinstaller --clean --noconfirm SignalScape.spec
# 产物固定输出到 output/<软件名>_v<版本号>/ （文件夹命名区分版本/形态）:
#     output/SignalScape_v<版本号>/SignalScape_v<版本号>.exe    onefile 单文件版
#     output/SignalScape_v<版本号>/SignalScape_v<版本号>/       onedir 目录版
#         （内含 SignalScape_v<版本号>.exe 与 _internal/）
# 文件/文件夹名与主界面标题中的软件名称（SignalScape_v<版本号>）一致。
#
# 瘦身口径（参考 build_app_main.spec 的 TOC 级白名单裁剪）:
#   1. 只保留 PySide2 的 QtCore/QtGui/QtWidgets 三个 Python 模块及其硬依赖
#      Qt5Core/Gui/Widgets/Qml/Network DLL；不再 collect_submodules('PySide2')、
#      不再 collect_data_files('PySide2')（后者会把 10MB icudtl.dat、4MB .pyi
#      存根、4.9MB 翻译、include 头文件、designer/linguist 等全部带进包）。
#   2. Qt 插件白名单：platforms/qwindows、imageformats(qgif/qico/qjpeg)、styles。
#   3. 丢弃离线桌面软件用不到的 ssl/hashlib(OpenSSL) 栈、tkinter 运行库，
#      以及 WebEngine/ANGLE/Quick/Pdf 等 Qt 组件。
#   4. matplotlib 只保留 DejaVuSans 四个字形文件，去掉 STIX/CM/其他字体、
#      afm/pdfcorefonts、sample_data。
#   5. lxml 只保留 etree/_elementpath（python-docx 仅需 etree）；docx 去掉
#      default-docx-template 冗余模板；去掉 *.dist-info 元数据。
#   6. PYZ 压缩；保留 UPX 压缩（若打包机未装 UPX，PyInstaller 自动跳过）。
# ============================================================

import os
import re
import sys
import importlib.util
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

PROJECT_ROOT = os.path.dirname(os.path.abspath(SPEC))
ICON_PATH = os.path.join(PROJECT_ROOT, 'Dashboard.ico')

# ============================================================
# 产物命名与固定输出目录：软件名_v版本号
# ============================================================
# 从版本单一数据源 app/version.py 读取版本常量（不 import，避免加载 PySide2/Matplotlib）
with open(os.path.join(PROJECT_ROOT, 'app', 'version.py'), encoding='utf-8') as _fh:
    _src = _fh.read()
_maj = re.search(r'^APP_VERSION_MAJOR\s*=\s*(\d+)', _src, re.M)
_min = re.search(r'^APP_VERSION_MINOR\s*=\s*(\d+)', _src, re.M)
_pat = re.search(r'^APP_VERSION_PATCH\s*=\s*(\d+)', _src, re.M)
APP_VER = '%s.%s.%s' % (_maj.group(1) if _maj else '0',
                        _min.group(1) if _min else '0',
                        _pat.group(1) if _pat else '0')
PKG_NAME = 'SignalScape_v%s' % APP_VER          # 打包文件/文件夹名 = 主界面软件名称
OUT_ROOT = os.path.join(PROJECT_ROOT, 'output')
PKG_OUT_DIR = os.path.join(OUT_ROOT, PKG_NAME)
os.makedirs(PKG_OUT_DIR, exist_ok=True)
# 固定输出到 output/<PKG_NAME>（覆盖命令行默认 --distpath）
from PyInstaller.config import CONF
CONF['distpath'] = PKG_OUT_DIR

# ============================================================
# PySide2 目录定位（不 import PySide2，避免打包机加载 Qt）
# ============================================================
_ps_spec = importlib.util.find_spec('PySide2')
PYSIDE2_DIR = ''
if _ps_spec is not None and _ps_spec.submodule_search_locations:
    PYSIDE2_DIR = list(_ps_spec.submodule_search_locations)[0]

# ============================================================
# 隐藏导入：只声明真正用到的模块
# ============================================================
_KEEP_PYSIDE2_MODULES = ('QtCore', 'QtGui', 'QtWidgets')
pyside2_hidden_imports = ['PySide2'] + ['PySide2.' + m for m in _KEEP_PYSIDE2_MODULES]

# 其余 PySide2.Qt* 模块全部排除（按包内 Qt*.pyd 目录自动枚举，换 PySide2 版本不遗漏）
pyside2_exclude_modules = []
if PYSIDE2_DIR:
    for _fn in sorted(os.listdir(PYSIDE2_DIR)):
        if _fn.startswith('Qt') and _fn.endswith('.pyd'):
            _mod = _fn[:-4]                       # 例如 QtCore / QtSvg
            if _mod not in _KEEP_PYSIDE2_MODULES:
                pyside2_exclude_modules.append('PySide2.' + _mod)

# 收集 python-calamine（Excel .xls/.xlsx 读取，Rust 编译扩展，需随包携带二进制）
try:
    calamine_binaries = []
    calamine_hidden_imports = collect_submodules('python_calamine')
except Exception:
    calamine_binaries = []
    calamine_hidden_imports = ['python_calamine']

# 收集 python-docx（性能数据自动录取读写记录表 docx；依赖 lxml，含默认模板等数据文件）
try:
    docx_hidden_imports = collect_submodules('docx')
    _docx_datas_raw = collect_data_files('docx')
except Exception:
    docx_hidden_imports = ['docx']
    _docx_datas_raw = []
# collect_data_files 返回 (源文件, 目标目录)；剔除运行时未引用的 default-docx-template
docx_datas = [
    (src, dst) for (src, dst) in _docx_datas_raw
    if 'default-docx-template' not in dst.replace('\\', '/').lower()
]

extra_hidden_imports = [
    # --- matplotlib Qt 后端 ---
    'matplotlib.backends.backend_qt5agg',
    'matplotlib.backends.backend_qt',
    'matplotlib.backends.qt_compat',
    'matplotlib.backends.qt_editor.figureoptions',
    # 「保存图像」支持 PDF：Figure.savefig('x.pdf') 运行期按字符串动态 import
    # matplotlib.backends.backend_pdf，静态分析看不见，需显式声明
    'matplotlib.backends.backend_pdf',

    # --- nptdms ---
    'nptdms.tdms',
    'nptdms.types',
    'nptdms.utils',

    # --- python-docx / lxml（性能数据自动录取）---
    'docx',
    'lxml',
    'lxml.etree',
    'lxml._elementpath',

    # --- numpy ---
    # numpy 1.24 的 numpy.core._add_newdocs 在 import 时会 import
    # numpy.core._multiarray_tests（不在钩子自动收集范围内，缺了启动即崩溃）
    'numpy.core._multiarray_tests',
    'numpy.core._multiarray_umath',
    'numpy.lib.format',
    # numpy.random.bit_generator 通过 secrets 取熵源（纯标准库，不含 ssl 依赖）
    'secrets',
]

hidden_imports = (pyside2_hidden_imports + extra_hidden_imports
                  + calamine_hidden_imports + docx_hidden_imports)

# ============================================================
# 排除不需要的模块（减小体积）
# ============================================================
excludes = [
    # --- 其他 GUI 框架 ---
    'tkinter', '_tkinter', 'Tkinter',
    'wx', 'wx._core', 'wx._gdi', 'wx._misc', 'wx._html', 'wx._adv',
    'PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets',
    'PyQt6', 'PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets',
    'PySide6',

    # --- 本应用不需要的 PySide2 模块（目录枚举 + 固定项兜底）---
    'PySide2.QtWebEngine', 'PySide2.QtWebView', 'PySide2.QtQml',
    'PySide2.QtQuick', 'PySide2.QtQuickWidgets', 'PySide2.QtQuick3D',
    'PySide2.Qt3DCore', 'PySide2.Qt3DRender', 'PySide2.Qt3DAnimation',
    'PySide2.Qt3DInput', 'PySide2.Qt3DLogic', 'PySide2.Qt3DExtras',
    'PySide2.QtCharts', 'PySide2.QtDataVisualization', 'PySide2.QtLocation',
    'PySide2.QtMultimedia', 'PySide2.QtPositioning', 'PySide2.QtSensor',
    'PySide2.QtSerialPort', 'PySide2.QtSql', 'PySide2.QtTest',
    'PySide2.QtConcurrent', 'PySide2.QtHelp', 'PySide2.QtPrintSupport',
    'PySide2.QtXmlPatterns', 'PySide2.QtXml', 'PySide2.QtSvg',
    'PySide2.QtOpenGL', 'PySide2.QtUiTools', 'PySide2.QtBluetooth',
    'PySide2.QtNfc', 'PySide2.QtRemoteObjects', 'PySide2.QtScxml',
    'PySide2.QtTextToSpeech', 'PySide2.QtVirtualKeyboard',
    'PySide2.QtDesigner', 'PySide2.QtPdf', 'PySide2.QtNetwork',
    'PySide2.QtGamepad', 'PySide2.QtSerialBus', 'PySide2.QtNetworkAuth',
    'PySide2.QtScript', 'PySide2.QtScriptTools', 'PySide2.QtBodymovin',
    'PySide2.QtPurchasing', 'PySide2.QtDBus',
] + pyside2_exclude_modules

excludes += [
    # --- 不需要的 matplotlib 后端 ---
    'matplotlib.backends.backend_wxagg',
    'matplotlib.backends.backend_wx',
    'matplotlib.backends.backend_tkagg',
    'matplotlib.backends.backend_tkcairo',
    'matplotlib.backends.backend_gtk3agg',
    'matplotlib.backends.backend_gtk3cairo',
    'matplotlib.backends.backend_gtk4agg',
    'matplotlib.backends.backend_gtk4cairo',
    'matplotlib.backends.backend_macosx',
    'matplotlib.backends.backend_webagg',
    'matplotlib.backends.backend_webagg_core',
    'matplotlib.backends.backend_nbagg',
    'matplotlib.backends.backend_cairo',
    'matplotlib.backends.backend_pgf',
    'matplotlib.backends.backend_ps',
    'matplotlib.backends.backend_template',

    # --- lxml 仅保留 etree（python-docx 只用 lxml.etree）---
    'lxml.html', 'lxml.objectify', 'lxml.isoschematron', 'lxml.sax',
    'lxml.builder', 'lxml.cssselect', 'lxml.ElementInclude',
    'lxml.doctestcompare', 'lxml.pyclasslookup', 'lxml.usedoctest',

    # --- Pillow 可选扩展（WebP/ImageCms 用不到，Image.init 自动忽略缺失插件）---
    'PIL._webp', 'PIL._imagingcms',

    # --- scipy（未使用）---
    'scipy', 'scipy.signal', 'scipy.optimize', 'scipy.sparse',
    'scipy.stats', 'scipy.interpolate', 'scipy.fft',

    # --- Jupyter ---
    'IPython', 'IPython.core', 'IPython.display',
    'jupyter', 'jupyter_client', 'jupyter_core',
    'notebook', 'nbformat', 'nbconvert',
    'traitlets', 'ipykernel',

    # --- ZMQ ---
    'zmq', 'pyzmq', 'tornado',

    # --- Web / 网络 / 加密（离线桌面软件不需要）---
    'django', 'flask', 'jinja2', 'markupsafe',
    'werkzeug', 'click',
    'ssl', '_ssl', '_hashlib',
    'http.server',
    'urllib3', 'certifi', 'chardet', 'idna',

    # --- 数据库 ---
    'sqlalchemy', 'sqlite3', '_sqlite3',

    # --- 测试 ---
    'pytest', 'nose', 'coverage', 'unittest.mock',

    # --- 构建工具 ---
    'setuptools', 'distutils', 'wheel', 'pip',
    'pkg_resources.extern',

    # --- 密码学 ---
    'Crypto', 'cryptography', 'bcrypt',

    # --- XML ---
    'xml.dom',

    # --- 文档 ---
    'sphinx', 'docutils',

    # --- 其他 ---
    'multiprocessing',
    'curses', '_curses',
    'asyncio',
    'lzma', '_lzma',
    'ctypes.test',
    'numpy.tests',
    'numpy.distutils', 'numpy.f2py', 'numpy.testing',
    'pandas.tests',
    'pandas.io.html', 'pandas.io.excel', 'pandas.io.sql',
    'pandas.io.parquet', 'pandas.io.feather', 'pandas.io.orc',
    'pandas.io.stata', 'pandas.io.spss',
    'matplotlib.tests',
    'pydoc', 'doctest',

    # --- 本应用未使用的第三方库（传递依赖误入，TOC 过滤再兜底）---
    'numba', 'llvmlite', 'pandas', 'h5py', 'Cython', 'scipy',
]

# ============================================================
# datas / binaries（Analysis 输入格式：(源路径, 目标目录)）
# ============================================================
datas = []
if os.path.isfile(ICON_PATH):
    datas.append((ICON_PATH, '.'))          # 运行时 QIcon 从 _MEIPASS/Dashboard.ico 加载
datas += docx_datas

# Qt 插件白名单（conda 布局在 PySide2/plugins/<类型>/ 下，运行时 rthook 将
# QT_PLUGIN_PATH 指向 _MEIPASS/PySide2/plugins，故目标目录保持一致）
_QT_PLUGIN_WHITELIST = (
    ('platforms', 'qwindows.dll'),
    ('imageformats', 'qgif.dll'),
    ('imageformats', 'qico.dll'),
    ('imageformats', 'qjpeg.dll'),
    ('styles', 'qwindowsvistastyle.dll'),
)
pyside2_plugin_binaries = []
if PYSIDE2_DIR:
    for _sub, _fn in _QT_PLUGIN_WHITELIST:
        _p = os.path.join(PYSIDE2_DIR, 'plugins', _sub, _fn)
        if os.path.isfile(_p):
            pyside2_plugin_binaries.append((_p, 'PySide2/plugins/' + _sub))

# 补收 conda 原生库依赖（<env>/Library/bin）：PyInstaller 默认不收集 conda 版
# Pillow/matplotlib 在 Library/bin 的原生依赖（jpeg/tiff/openjp2/lcms2/webp/
# freetype 等），冻结后 import matplotlib -> PIL 会报 "_imaging DLL load failed"。
def _collect_libbin_binaries(seed_names):
    try:
        import pefile
    except ImportError:
        pefile = None
    libbin = os.path.join(sys.prefix, 'Library', 'bin')
    picked, queue, seen = {}, list(seed_names), set()
    while queue:
        name = queue.pop(0)
        low = name.lower()
        if low in seen:
            continue
        seen.add(low)
        path = os.path.join(libbin, name)
        if not os.path.isfile(path):
            continue
        picked[name] = path
        if pefile is None:
            continue
        try:
            pe = pefile.PE(path)
            for e in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
                queue.append(e.dll.decode('utf-8', 'ignore'))
        except Exception:
            pass
    return [(p, '.') for n, p in picked.items()]


_libbin_bins = _collect_libbin_binaries([
    'freetype.dll',                                      # matplotlib.ft2font
    'jpeg8.dll', 'tiff.dll', 'openjp2.dll', 'lcms2.dll',  # PIL._imaging / _imagingcms
    'libwebp.dll', 'libwebpmux.dll', 'libwebpdemux.dll',  # PIL._webp
])

binaries = (list(pyside2_plugin_binaries) + list(_libbin_bins)
            + list(calamine_binaries))

# ============================================================
# Analysis
# ============================================================
a = Analysis(
    ['SignalScape.py'],
    pathex=[PROJECT_ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

# ============================================================
# 产物瘦身：Analysis 后 TOC 级白名单过滤
# （PyInstaller 6 的 a.binaries / a.datas 条目为 (包内相对路径, 源文件, 类型)，
#   Windows 下路径分隔符为反斜杠，一律归一化为小写正斜杠再比较）
# ============================================================
_KEEP_QT_DLLS = {
    'qt5core.dll', 'qt5gui.dll', 'qt5widgets.dll',
    'qt5qml.dll', 'qt5network.dll',          # pyside2.abi3.dll 硬依赖链
}
_KEEP_PYSIDE2_RUNTIME = {
    # Qt5Core/Qt5Widgets 显式依赖 msvcp140_1.dll（根目录没有这份，必须留在 PySide2/）；
    # msvcp140/vcruntime140 等根目录已有同版本副本，由 _internal(PATH) 解析，避免重复
    'msvcp140_1.dll',
    'pyside2.abi3.dll',
}
_KEEP_PYSIDE2_PYD = {'qtcore.pyd', 'qtgui.pyd', 'qtwidgets.pyd'}
_KEEP_IMAGEFORMATS = {'qgif.dll', 'qico.dll', 'qjpeg.dll'}
# 应用只使用常规/粗体（无斜体样式），仅保留 DejaVuSans 常规与粗体两件
_KEEP_MPL_TTF = {'dejavusans.ttf', 'dejavusans-bold.ttf'}

_DROP_PREFIXES = (
    # PySide2 非运行期内容
    'pyside2/qml/', 'pyside2/translations/', 'pyside2/resources/',
    'pyside2/include/', 'pyside2/typesystems/', 'pyside2/examples/',
    'pyside2/glue/',
    # matplotlib 示例数据
    'matplotlib/mpl-data/sample_data/',
    # docx 冗余模板
    'docx/templates/default-docx-template/',
    # lxml 非 etree 内容
    'lxml/html/', 'lxml/isoschematron/',
    # 未使用的第三方包 / PySide2 开发产物
    'llvmlite/', 'numba/', 'pandas/', 'h5py/', 'cython/',
)
_DROP_BINS = {
    # OpenSSL 栈（离线软件无网络功能，hashlib 自动回退纯 Python 实现）
    '_ssl.pyd', '_hashlib.pyd',
    'libssl-3-x64.dll', 'libcrypto-3-x64.dll',
    'libssl-1_1-x64.dll', 'libcrypto-1_1-x64.dll',
    # 数据库 / tkinter 运行库
    'sqlite3.dll', '_sqlite3.pyd',
    'tcl86t.dll', 'tk86t.dll', '_tkinter.pyd',
    # Qt ANGLE / 软件 OpenGL / 其他未用 Qt 组件（防止钩子兜底带入）
    'opengl32sw.dll', 'd3dcompiler_47.dll', 'libegl.dll', 'libglesv2.dll',
    'qt5pdf.dll', 'qt5quick.dll', 'qt5virtualkeyboard.dll', 'qt5qmlmodels.dll',
    'qt5svg.dll', 'qt5xml.dll', 'qt5opengl.dll', 'qt5concurrent.dll',
    'qt5printsupport.dll', 'qt5xmlpatterns.dll',
    # Pillow 可选插件（PIL.Image.init 对缺失插件按 ImportError 忽略）：
    # WebP / ImageCms 本应用用不到，连带其原生依赖一并裁掉
    'lcms2.dll', 'libwebp.dll', 'libwebpmux.dll', 'libwebpdemux.dll',
    'libsharpyuv.dll',
}
_DROP_RTHOOKS = ('pyi_rth__tkinter',)


def _keep_entry(entry):
    name = entry[0].replace('\\', '/').lower()
    base = name.rsplit('/', 1)[-1]

    # WebEngine 一律清理
    if 'qtwebengine' in name:
        return False
    if base.endswith(('.pyi', '.typed')):
        return False
    if base in _DROP_BINS:
        return False
    # dist-info / egg-info 元数据：nptdms 启动时用 importlib.metadata 读版本号，
    # 其 dist-info 必须保留；其余（如 pandas 的元数据）裁掉
    if name.split('/', 1)[0].endswith(('.dist-info', '.egg-info')):
        return (name.startswith('nptdms-')
                and name.split('/', 1)[0].endswith('.dist-info'))
    for pfx in _DROP_PREFIXES:
        if name.startswith(pfx):
            return False

    # --- lxml：仅保留 etree / _elementpath ---
    if name.startswith('lxml/'):
        return base.startswith('etree.') or base.startswith('_elementpath.')

    # --- matplotlib：字体白名单（仅 DejaVuSans 四件套），afm/pdfcorefonts 全裁 ---
    if name.startswith('matplotlib/mpl-data/fonts/'):
        if '/fonts/ttf/' in name:
            return base in _KEEP_MPL_TTF
        return False

    # --- PySide2：顶层 DLL / pyd 白名单 + 插件白名单 ---
    if name.startswith('pyside2/'):
        rest = name[len('pyside2/'):]
        if '/' in rest:
            parts = rest.split('/')
            if parts[0] == 'plugins' and len(parts) >= 3:
                sub, fn = parts[1], parts[-1]
                if sub == 'platforms':
                    return fn == 'qwindows.dll'
                if sub == 'imageformats':
                    return fn in _KEEP_IMAGEFORMATS
                if sub == 'styles':
                    return True
            return False
        if base.endswith(('.pyi', '.lib', '.exe', '.qm', '.py')):
            return False
        if base.endswith('.pyd'):
            return base in _KEEP_PYSIDE2_PYD
        if base.endswith('.dll'):
            return base in _KEEP_QT_DLLS or base in _KEEP_PYSIDE2_RUNTIME
        return False

    # --- shiboken2：只保留运行库，嵌套的 VC 运行库重复副本裁掉 ---
    if name.startswith('shiboken2/'):
        rest = name[len('shiboken2/'):]
        if '/' in rest:
            return False
        return base in ('shiboken2.abi3.dll', 'shiboken2.pyd')

    return True


a.binaries = [e for e in a.binaries if _keep_entry(e)]
a.datas = [e for e in a.datas if _keep_entry(e)]
# 排除已排除模块的运行时钩子，防止装配期找不到被裁数据文件
a.scripts = [e for e in a.scripts
             if os.path.splitext(os.path.basename(e[0]))[0] not in _DROP_RTHOOKS]

# ============================================================
# PYZ + EXE
# ============================================================
# 控制台调试开关：设环境变量 SIGNALSCAPE_CONSOLE=1 -> 控制台 exe，
# 未处理异常/缺模块堆栈直接打到 stderr（窗口版只有弹窗，看不到栈）
_console_dbg = os.environ.get('SIGNALSCAPE_CONSOLE') == '1'
pyz = PYZ(a.pure, a.zipped_data, compress=True)
_icon = ICON_PATH if os.path.isfile(ICON_PATH) else None

# onedir 目录版
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name=PKG_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['python38.dll'],
    runtime_tmpdir=None,
    console=_console_dbg,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name=PKG_NAME,
)

# onefile 单文件版
exe_onefile = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=PKG_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['python38.dll'],
    runtime_tmpdir=None,
    console=_console_dbg,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
)
