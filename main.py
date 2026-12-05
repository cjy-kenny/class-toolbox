"""班级工具箱程序入口。

负责：初始化日志与数据目录、创建 Qt 应用、单实例检测、
数据库连接（首次启动自动建库建表）、主窗口展示、全局异常捕获。
"""
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from app import config, paths
from app.database import Database
from app.logger import get_logger, setup_logging
from app.single_instance import SingleInstanceGuard
from app.utils import AppError

logger = get_logger("main")


def global_exception_hook(exc_type, exc_value, exc_tb):
    """未捕获异常统一处理：写日志并弹窗提示，避免程序无声崩溃。"""
    detail = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    logger.critical("发生未捕获异常：\n%s", detail)
    if QApplication.instance() is not None:
        try:
            QMessageBox.critical(
                None, "程序错误",
                f"发生未预期的错误：{exc_value}\n\n详细信息已写入日志文件，程序将继续运行。")
        except Exception:
            pass
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def main() -> int:
    # 1) 数据目录与日志尽早初始化（失败不阻断，降级为控制台日志）
    try:
        paths.ensure_data_dirs()
    except OSError as exc:
        print(f"警告：数据目录创建失败（{exc}），日志将仅输出到控制台。")
    setup_logging()
    logger.info("========== 班级工具箱启动 ==========")

    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    app.setOrganizationName(config.ORG_NAME)
    app.setStyle("Fusion")

    # 2) 全局异常钩子
    sys.excepthook = global_exception_hook

    # 3) 实例检测：仅记录日志。数据库为 WAL 模式，允许多开且数据实时同步
    guard = SingleInstanceGuard()
    guard.try_acquire()

    # 4) 连接数据库（首次启动自动建库建表）
    try:
        db = Database()
        db.connect()
    except AppError as exc:
        logger.critical("数据库初始化失败：%s", exc)
        QMessageBox.critical(None, "启动失败",
                             f"{exc}\n\n请检查数据目录是否可写后重试。")
        return 1

    # 5) 创建并显示主窗口
    try:
        from app.ui.main_window import MainWindow
        window = MainWindow(db)
        window.show()
    except Exception as exc:
        logger.critical("界面初始化失败：%s", exc, exc_info=True)
        QMessageBox.critical(None, "启动失败",
                             f"界面初始化失败：{exc}\n详细信息已写入日志。")
        return 1

    logger.info("主窗口已显示，进入事件循环。")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
