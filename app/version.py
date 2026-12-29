# -*- coding: utf-8 -*-
"""版本号单一数据源（界面标题、打包文件名与文件夹名统一引用）。"""

APP_VERSION_MAJOR = 0   # 一级：按时设置，当前 0
APP_VERSION_MINOR = 1   # 二级：git 推送次数
APP_VERSION_PATCH = 17  # 三级：自上次推送以来的代码修改次数
APP_VERSION = "%d.%d.%d" % (APP_VERSION_MAJOR, APP_VERSION_MINOR, APP_VERSION_PATCH)
APP_NAME = "SignalScape"
APP_FULL_NAME = "%s_v%s" % (APP_NAME, APP_VERSION)   # 与打包文件名/文件夹名保持一致
