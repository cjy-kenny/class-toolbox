"""多实例支持：检测已有实例但不强制退出。

数据库已启用 WAL 模式，多个实例可并发读写同一数据库；
后打开的实例能看到先打开实例写入的数据（页面定时自动刷新）。
SingleInstanceGuard 保留"检测"能力供启动日志使用，try_acquire
不再阻止第二个实例启动。
"""
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from . import config
from .logger import get_logger

logger = get_logger("single_instance")


class SingleInstanceGuard:
    """检测已有实例（用于日志提示）；不再阻止多开。"""

    def __init__(self):
        self.server: QLocalServer | None = None
        self.key = f"{config.ORG_NAME}_Instance"

    def try_acquire(self) -> bool:
        """恒返回 True（允许启动）；同时记录是否已有实例在运行。"""
        probe = QLocalSocket()
        probe.connectToServer(self.key)
        if probe.waitForConnected(300):
            probe.disconnectFromServer()
            logger.info("检测到已有实例在运行，本次以多实例模式启动（数据实时同步）。")
        # 仍然监听，便于下一个实例检测
        QLocalServer.removeServer(self.key)
        self.server = QLocalServer()
        if not self.server.listen(self.key):
            logger.warning("实例监听失败（不影响功能）：%s", self.server.errorString())
        return True
