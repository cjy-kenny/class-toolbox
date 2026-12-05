"""设置服务：班级名称、课程节数、管理员密码等键值配置。"""
from .. import config
from ..utils import AppError, sha256_hex


class SettingsService:
    def __init__(self, db):
        self.db = db

    def get(self, key: str, default: str = "") -> str:
        return self.db.get_setting(key, default)

    def set(self, key: str, value: str) -> None:
        self.db.set_setting(key, value)

    # ---------- 班级名称 ----------
    def class_name(self) -> str:
        return self.get("class_name", config.DEFAULT_CLASS_NAME) or config.DEFAULT_CLASS_NAME

    def set_class_name(self, name: str) -> None:
        name = name.strip()
        if not name:
            raise AppError("班级名称不能为空。")
        self.set("class_name", name)

    # ---------- 课程节数 ----------
    def period_count(self) -> int:
        try:
            value = int(self.get("period_count", str(config.DEFAULT_PERIOD_COUNT)))
        except (TypeError, ValueError):
            value = config.DEFAULT_PERIOD_COUNT
        return max(config.MIN_PERIOD_COUNT, min(config.MAX_PERIOD_COUNT, value))

    def set_period_count(self, count: int) -> None:
        count = max(config.MIN_PERIOD_COUNT, min(config.MAX_PERIOD_COUNT, count))
        self.set("period_count", str(count))

    # ---------- 点名滚动速度 ----------
    def roll_call_interval_ms(self) -> int:
        """滚动间隔毫秒数：越小越快。"""
        try:
            value = int(self.get("roll_call_interval_ms",
                                 str(config.ROLL_CALL_DEFAULT_INTERVAL_MS)))
        except (TypeError, ValueError):
            value = config.ROLL_CALL_DEFAULT_INTERVAL_MS
        return max(config.ROLL_CALL_MIN_INTERVAL_MS,
                   min(config.ROLL_CALL_MAX_INTERVAL_MS, value))

    def set_roll_call_interval_ms(self, interval: int) -> None:
        interval = max(config.ROLL_CALL_MIN_INTERVAL_MS,
                       min(config.ROLL_CALL_MAX_INTERVAL_MS, interval))
        self.set("roll_call_interval_ms", str(interval))

    # ---------- 管理员密码（简单本地校验，不做加密承诺） ----------
    def admin_enabled(self) -> bool:
        return self.get("admin_password_enabled", "0") == "1"

    def set_admin_enabled(self, enabled: bool) -> None:
        self.set("admin_password_enabled", "1" if enabled else "0")

    def set_admin_password(self, password: str) -> None:
        password = password.strip()
        if not password:
            raise AppError("密码不能为空。")
        self.set("admin_password_hash", sha256_hex(password))

    def verify_admin_password(self, password: str) -> bool:
        stored = self.get("admin_password_hash", "")
        return bool(stored) and sha256_hex(password) == stored

    def version(self) -> str:
        return config.APP_VERSION
