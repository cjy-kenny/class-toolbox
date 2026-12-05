"""SQLite 数据库访问层：连接管理、建表、统一异常处理。

所有 SQL 均通过 Database 类执行；任何 sqlite3 异常都会被捕获、
记录日志，并转换为带中文提示的 AppError，避免程序崩溃。
"""
import sqlite3

from . import config, paths
from .logger import get_logger
from .utils import AppError

logger = get_logger("database")

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  student_no TEXT,
  gender TEXT,
  group_name TEXT,
  active INTEGER DEFAULT 1,
  note TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day_of_week INTEGER NOT NULL,  -- 1=周一 ... 7=周日
  period INTEGER NOT NULL,       -- 第几节
  subject TEXT,
  teacher TEXT,
  classroom TEXT,
  UNIQUE(day_of_week, period)
);

CREATE TABLE IF NOT EXISTS duty_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  duty_date TEXT NOT NULL,       -- YYYY-MM-DD
  student_id INTEGER NOT NULL,
  duty_type TEXT,
  note TEXT,
  FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  event_date TEXT NOT NULL,      -- YYYY-MM-DD
  event_type TEXT,
  note TEXT,
  pinned INTEGER DEFAULT 0,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS todos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  content TEXT,
  due_date TEXT,
  priority INTEGER DEFAULT 2,    -- 1高 2中 3低
  completed INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS roll_call_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER NOT NULL,
  called_at TEXT NOT NULL,
  FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);

CREATE INDEX IF NOT EXISTS idx_duty_assignments_date ON duty_assignments(duty_date);
CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date);
CREATE INDEX IF NOT EXISTS idx_roll_call_history_time ON roll_call_history(called_at);
"""

# 首次启动写入的默认设置（已存在的键不会被覆盖）
DEFAULT_SETTINGS = {
    "class_name": config.DEFAULT_CLASS_NAME,
    "version": config.APP_VERSION,
    "admin_password_enabled": "0",
    "admin_password_hash": "",
    "period_count": str(config.DEFAULT_PERIOD_COUNT),
    "roll_call_interval_ms": str(config.ROLL_CALL_DEFAULT_INTERVAL_MS),
}


class Database:
    """数据库封装：提供统一的查询 / 写入 / 设置读写接口。"""

    def __init__(self, db_path: str | None = None):
        self.path = db_path or paths.db_path()
        self.conn: sqlite3.Connection | None = None

    def connect(self) -> None:
        """连接数据库并初始化表结构（首次启动自动建库建表）。

        启用 WAL 模式：允许多个程序窗口/实例并发读写同一数据库，
        后打开的实例也能实时看到先打开实例写入的数据。
        """
        try:
            self.conn = sqlite3.connect(self.path, timeout=5.0)  # 并发写时最多等 5 秒
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            # WAL：写不阻塞读，多实例同时打开互不干扰
            self.conn.execute("PRAGMA journal_mode = WAL")
            self.conn.execute("PRAGMA busy_timeout = 5000")
            self.conn.executescript(SCHEMA)
            self.conn.commit()
            self._init_default_settings()
            logger.info("数据库连接成功（WAL 模式）：%s", self.path)
        except sqlite3.Error as exc:
            logger.critical("数据库初始化失败：%s", exc, exc_info=True)
            raise AppError(f"数据库初始化失败：{exc}\n数据文件位置：{self.path}") from exc

    def close(self) -> None:
        """关闭连接（恢复数据库时会先调用）。"""
        if self.conn is not None:
            try:
                self.conn.close()
            except sqlite3.Error:
                pass
            self.conn = None
            logger.info("数据库连接已关闭。")

    def _init_default_settings(self) -> None:
        """写入默认设置，已存在的键保持不变。"""
        try:
            for key, value in DEFAULT_SETTINGS.items():
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
                )
            self.conn.commit()
        except sqlite3.Error as exc:
            raise AppError(f"初始化默认设置失败：{exc}") from exc

    def _ensure_connected(self) -> None:
        if self.conn is None:
            raise AppError("数据库尚未连接，请重启程序。")

    # ---------------- 查询 ----------------
    def query(self, sql: str, params=()) -> list:
        """执行 SELECT（每次先同步 WAL，保证看到其他实例的最新数据）。

        SQLite 的 WAL 模式下，长连接若不主动 checkpoint，
        可能一直读到本连接的旧快照；这里通过结束隐式事务来
        获取其他实例新写入的数据。
        """
        self._ensure_connected()
        try:
            rows = self.conn.execute(sql, params).fetchall()
            self.conn.commit()  # 结束读事务，下次查询能看到其他实例的最新写入
            return rows
        except sqlite3.Error as exc:
            logger.error("查询失败：%s | SQL: %s", exc, sql)
            raise AppError(f"读取数据失败：{exc}") from exc

    def query_one(self, sql: str, params=()):
        """执行 SELECT，返回第一行或 None。"""
        rows = self.query(sql, params)
        return rows[0] if rows else None

    # ---------------- 写入 ----------------
    def execute(self, sql: str, params=()) -> int:
        """执行单条写入语句并提交，返回 lastrowid。失败时自动回滚。"""
        self._ensure_connected()
        try:
            with self.conn:  # 事务：成功提交，异常自动回滚
                cur = self.conn.execute(sql, params)
            return cur.lastrowid
        except sqlite3.IntegrityError as exc:
            logger.error("唯一性约束冲突：%s | SQL: %s", exc, sql)
            raise AppError("保存失败：存在重复数据（例如课程位置重复）。") from exc
        except sqlite3.Error as exc:
            logger.error("写入失败：%s | SQL: %s", exc, sql)
            raise AppError(f"保存数据失败：{exc}") from exc

    def execute_many(self, sql: str, seq_of_params) -> None:
        """批量执行写入语句（同一事务，失败自动回滚）。"""
        self._ensure_connected()
        try:
            with self.conn:
                self.conn.executemany(sql, seq_of_params)
        except sqlite3.Error as exc:
            logger.error("批量写入失败：%s", exc)
            raise AppError(f"批量保存数据失败：{exc}") from exc

    # ---------------- 设置键值 ----------------
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.query_one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row is not None else default

    def set_setting(self, key: str, value: str) -> None:
        self.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )

    # ---------------- 清空全部业务数据 ----------------
    WIPE_TABLES = ("roll_call_history", "duty_assignments", "todos",
                   "events", "courses", "students")

    def wipe_all_data(self) -> int:
        """清空全部业务数据（名单、课程、值日、倒计时、待办、点名历史）。

        - settings 表保留（班级名称、管理员密码、速度偏好等不动）；
        - 先关闭外键级联约束再逐表 DELETE，最后重置自增计数；
        - 整体在同一事务中执行，任一步失败自动回滚；
        - 返回删除的总行数。仅供设置页「清空全部数据」在多重确认后调用。
        """
        self._ensure_connected()
        try:
            with self.conn:
                self.conn.execute("PRAGMA foreign_keys = OFF")
                total = 0
                for table in self.WIPE_TABLES:
                    cur = self.conn.execute(f"DELETE FROM {table}")
                    total += cur.rowcount or 0
                    self.conn.execute(
                        "DELETE FROM sqlite_sequence WHERE name = ?", (table,))
                self.conn.execute("PRAGMA foreign_keys = ON")
            logger.warning("已清空全部业务数据，共删除 %d 行（settings 保留）。", total)
            return total
        except sqlite3.Error as exc:
            logger.error("清空全部数据失败：%s", exc, exc_info=True)
            raise AppError(f"清空数据失败：{exc}") from exc
