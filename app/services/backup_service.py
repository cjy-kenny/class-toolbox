"""数据库备份与恢复服务。

- 备份使用 SQLite backup API，程序运行中也可安全备份；
- 恢复前先校验备份文件，再复制到临时文件验证，最后原子替换，
  避免中途失败损坏现有数据；恢复后需要重启程序。
"""
import os
import shutil
import sqlite3

from ..logger import get_logger
from ..utils import AppError

logger = get_logger("backup")

# 班级工具箱数据库应包含的全部数据表
REQUIRED_TABLES = {"students", "courses", "duty_assignments", "events",
                   "todos", "roll_call_history", "settings"}


class BackupService:
    def __init__(self, db):
        self.db = db

    def backup(self, target_path: str) -> str:
        """备份当前数据库到目标路径，返回目标路径。"""
        if self.db.conn is None:
            raise AppError("数据库尚未连接，请重启程序。")
        if not target_path:
            raise AppError("请选择备份保存位置。")
        try:
            dst = sqlite3.connect(target_path)
            try:
                self.db.conn.backup(dst)
            finally:
                dst.close()
        except (sqlite3.Error, OSError) as exc:
            logger.error("备份失败：%s", exc, exc_info=True)
            raise AppError(
                f"备份失败：{exc}\n请确认目标位置可写"
                f"（建议保存到桌面、文档等目录，不要保存到系统受保护目录）。") from exc
        logger.info("数据库备份成功：%s -> %s", self.db.path, target_path)
        return target_path

    def _validate_db_file(self, path: str) -> None:
        """校验文件是有效的班级工具箱数据库。"""
        if not os.path.isfile(path):
            raise AppError("所选文件不存在，请重新选择。")
        try:
            # 以只读 URI 方式打开，路径中的反斜杠需转为正斜杠
            uri = "file:" + path.replace("\\", "/") + "?mode=ro"
            check = sqlite3.connect(uri, uri=True)
            try:
                rows = check.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            finally:
                check.close()
        except sqlite3.Error as exc:
            raise AppError(f"所选文件不是有效的数据库文件：{exc}") from exc
        names = {r[0] for r in rows}
        missing = REQUIRED_TABLES - names
        if missing:
            raise AppError(
                "所选文件不是班级工具箱的备份文件（缺少数据表：" +
                "、".join(sorted(missing)) + "）。")

    @staticmethod
    def _cleanup_tmp(tmp_path: str) -> None:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass

    def restore(self, source_path: str) -> None:
        """从备份文件恢复数据库。恢复成功后连接关闭，需重启程序。"""
        self._validate_db_file(source_path)

        # 1) 复制到数据目录临时文件并再次校验，避免直接覆盖时中途失败损坏数据
        tmp_path = self.db.path + ".restore_tmp"
        try:
            shutil.copyfile(source_path, tmp_path)
            self._validate_db_file(tmp_path)
        except AppError:
            self._cleanup_tmp(tmp_path)
            raise
        except (OSError, sqlite3.Error) as exc:
            self._cleanup_tmp(tmp_path)
            logger.error("恢复失败：%s", exc, exc_info=True)
            raise AppError(f"恢复失败：{exc}") from exc

        # 2) 关闭当前连接后原子替换数据库文件
        self.db.close()
        try:
            os.replace(tmp_path, self.db.path)
            # 删除可能存在的 WAL 残留文件，避免新旧数据混用
            for suffix in ("-wal", "-shm"):
                wal = self.db.path + suffix
                if os.path.exists(wal):
                    os.remove(wal)
        except OSError as exc:
            logger.error("替换数据库文件失败：%s", exc, exc_info=True)
            raise AppError(
                f"恢复失败：无法覆盖当前数据库文件（{exc}）。\n"
                f"请关闭程序后，手动把备份文件复制到：{self.db.path}") from exc
        logger.info("数据库恢复成功：%s -> %s", source_path, self.db.path)
