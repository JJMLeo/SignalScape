# -*- coding: utf-8 -*-
"""SignalScape 启动入口（兼容导出层）。

项目采用分层架构（依赖方向：ui → services → domain/data/infrastructure → core）：
- ``app.core``            内核层：版本号、全局配置、日志、业务异常
- ``app.domain``          领域层：纯业务规则（分析计算、通道筛选、自动录取领域包）
- ``app.data``            数据访问层：TDMS/Excel loaders、自动录取数据源、DataManager
- ``app.infrastructure``  基础设施层：CSV/图表/docx 适配
- ``app.services``        应用服务层：AnalysisService / ExportService / AutoRecordService
- ``app.ui``              表示层：PySide2 主窗口、视图、控件、对话框、主题

本文件保留为启动入口，并继续导出原有顶层符号，兼容历史脚本与测试导入。
"""
import logging

from PySide2.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox  # noqa: F401

from app.version import (  # noqa: F401
    APP_VERSION_MAJOR, APP_VERSION_MINOR, APP_VERSION_PATCH,
    APP_VERSION, APP_NAME, APP_FULL_NAME,
)
from app.core.config import Config  # noqa: F401
from app.core.errors import (  # noqa: F401
    SignalScapeError, DataLoadError, TdmsLoadError, ExcelLoadError,
    ExportError, AutoRecordError,
)
from app.data.data_manager import DataManager  # noqa: F401
from app.data.tdms_loader import open_tdms_file, index_tdms_channels  # noqa: F401
from app.data.excel_loader import (  # noqa: F401
    read_excel_dataset, parse_hms_to_seconds, to_monotonic_seconds,
)
from app.data.tdms_source import TdmsSource  # noqa: F401
from app.domain.analysis import (  # noqa: F401
    nearest_index, downsample, extract_simple_name, make_time_axis,
    calc_effective_value, get_region_statistics, get_original_value,
)
from app.domain.filtering import should_exclude_channel  # noqa: F401
from app.domain import auto_record as auto_record_domain  # noqa: F401
from app.infrastructure import (  # noqa: F401
    export_data_csv, export_effective_values_csv, save_figure,
    parse_record_docx, fill_record_docx, plot_curves,
)
from app.services.analysis_service import AnalysisService  # noqa: F401
from app.services.export_service import ExportService  # noqa: F401
from app.services import auto_record_service as auto_record  # noqa: F401
from app.services.auto_record_service import (  # noqa: F401
    AutoRecordService, AutoRecordOutcome, run_auto_record,
)
from app.ui.theme import STYLESHEET  # noqa: F401
from app.ui.bridge import SignalBridge, _set_status_text_safe  # noqa: F401
from app.ui.controllers.loading_controller import load_tdms_file_with_progress  # noqa: F401
from app.ui.widgets.delegates import (  # noqa: F401
    ColorDelegate, CheckboxDelegate, LineStyleDelegate,
)
from app.ui.widgets.popups import (  # noqa: F401
    ColorPopupWidget, LineStylePopupWidget, LineWidthPopupWidget,
)
from app.ui.widgets.frozen_table import FrozenTableWidget  # noqa: F401
from app.ui.widgets.placeholder import PlaceholderLineEdit  # noqa: F401
from app.ui.widgets.hover_button import HoverButton  # noqa: F401
from app.ui.views.plot_view import PlotView, MatplotlibPlotPanel  # noqa: F401
from app.ui.views.parameter_table import ParameterTableView, ParameterGridPanel  # noqa: F401
from app.ui.dialogs.progress import ProgressDialog  # noqa: F401
from app.ui.dialogs.import_options import ImportOptionsDialog  # noqa: F401
from app.ui.dialogs.effective_value import EffectiveValueDialog  # noqa: F401
from app.ui.dialogs.save_image import SaveImageDialog  # noqa: F401
from app.ui.dialogs.user_guide import UserGuideDialog  # noqa: F401
from app.ui.dialogs.auto_record import AutoRecordDialog  # noqa: F401
from app.ui.main_window import MainWindow, SignalScapeMainWindow  # noqa: F401
from app.ui.application import main, _resolve_app_icon, _setup_windows_dpi  # noqa: F401

logger = logging.getLogger("SignalScape")


if __name__ == "__main__":
    main()
