# -*- coding: utf-8 -*-
"""表示层基础控件集合。"""
from app.ui.widgets.delegates import (
    ColorDelegate, CheckboxDelegate, LineStyleDelegate,
)
from app.ui.widgets.popups import (
    ColorPopupWidget, LineStylePopupWidget, LineWidthPopupWidget,
)
from app.ui.widgets.frozen_table import FrozenTableWidget
from app.ui.widgets.placeholder import PlaceholderLineEdit
from app.ui.widgets.hover_button import HoverButton

__all__ = [
    'ColorDelegate', 'CheckboxDelegate', 'LineStyleDelegate',
    'ColorPopupWidget', 'LineStylePopupWidget', 'LineWidthPopupWidget',
    'FrozenTableWidget', 'PlaceholderLineEdit', 'HoverButton',
]
