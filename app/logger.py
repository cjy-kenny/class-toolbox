"""日志模块：同时输出到控制台与滚动日志文件。

日志文件位置：%APPDATA%\\ClassToolbox\\logs\\app.log
格式：时间 [级别] 模块: 消息
"""
import logging
from logging.handlers import RotatingFileHandler

from . import paths

_LOG_NAME = "classtoolbox"
_initialized = False


def setup_logging() -> logging.Logger:
    """初始化日志（幂等，可重复调用）。文件日志创建失败时仅使用控制台输出。"""
    global _initialized
    logger = logging.getLogger(_LOG_NAME)
    if _initialized:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    # 控制台输出（开发调试用，打包 windowed 模式下不可见）
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    # 文件输出：单文件 1MB，最多保留 5 个历史文件
    try:
        handler = RotatingFileHandler(
            paths.log_file_path(),
            maxBytes=1 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    except OSError as exc:
        logger.warning("日志文件创建失败，仅使用控制台日志：%s", exc)

    logger.propagate = False
    _initialized = True
    return logger


def get_logger(name: str) -> logging.Logger:
    """获取子模块日志器，例如 get_logger("database")。"""
    return logging.getLogger(f"{_LOG_NAME}.{name}")
