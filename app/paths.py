"""路径管理：兼容开发环境与 PyInstaller onefile 打包环境。

数据一律保存在 %APPDATA%\\ClassToolbox，不写入 exe 所在目录，
避免程序目录无写权限（Program Files 等）导致的问题。
"""
import os
import sys
from datetime import datetime

APP_DATA_DIR_NAME = "ClassToolbox"


def is_frozen() -> bool:
    """是否处于 PyInstaller 打包环境。"""
    return getattr(sys, "frozen", False)


def base_resource_dir() -> str:
    """只读资源目录：打包时为 onefile 解包目录（sys._MEIPASS），开发时为项目根目录。"""
    if is_frozen():
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_install_dir() -> str:
    """exe 或源码所在目录（可写性不做保证，仅用于展示）。"""
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_dir() -> str:
    """数据目录：%APPDATA%\\ClassToolbox；无 APPDATA 环境变量时回退到用户主目录。"""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return os.path.join(appdata, APP_DATA_DIR_NAME)
    return os.path.join(os.path.expanduser("~"), f".{APP_DATA_DIR_NAME.lower()}")


def logs_dir() -> str:
    return os.path.join(data_dir(), "logs")


def log_file_path() -> str:
    return os.path.join(logs_dir(), "app.log")


def db_path() -> str:
    return os.path.join(data_dir(), "data.db")


def backup_default_name() -> str:
    """默认备份文件名：ClassToolbox_backup_YYYYMMDD_HHMMSS.db"""
    return datetime.now().strftime("ClassToolbox_backup_%Y%m%d_%H%M%S.db")


def ensure_data_dirs() -> str:
    """确保数据目录与日志目录存在，返回数据目录路径。创建失败时抛出 OSError 由调用方处理。"""
    os.makedirs(logs_dir(), exist_ok=True)
    return data_dir()
