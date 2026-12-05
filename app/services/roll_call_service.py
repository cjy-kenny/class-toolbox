"""随机点名服务：维护「本轮不重复」名单池并记录点名历史。"""
import random

from .. import config
from ..utils import now_str
from .student_service import StudentService


class RollCallService:
    def __init__(self, db):
        self.db = db
        self.students = StudentService(db)
        # 本轮尚未点到学生 id 列表；None 表示本轮尚未开始
        self.pool: list | None = None

    def active_students(self) -> list:
        return self.students.list_active()

    def pool_started(self) -> bool:
        return self.pool is not None

    def reset_pool(self) -> None:
        """重置本轮：恢复全部启用学生。"""
        self.pool = [s.id for s in self.active_students() if s.id is not None]

    def remaining_count(self) -> int:
        """本轮剩余未点名人数（本轮未开始时为 0）。"""
        return 0 if self.pool is None else len(self.pool)

    def draw(self, no_repeat: bool):
        """抽取一名学生并从池中移除（no_repeat 时）。

        返回 Student；本轮已点完或没有启用学生时返回 None。
        """
        students = self.active_students()
        if not students:
            return None
        if no_repeat:
            if self.pool is None:
                self.reset_pool()
            # 清理本轮中途被停用/删除的学生，保证池内学生可用
            active_ids = {s.id for s in students}
            self.pool = [sid for sid in self.pool if sid in active_ids]
            if not self.pool:
                return None
            student_id = self.pool.pop(random.randrange(len(self.pool)))
            return self.students.get(student_id)
        return random.choice(students)

    def record(self, student_id: int) -> None:
        """写入点名历史。"""
        self.db.execute(
            "INSERT INTO roll_call_history (student_id, called_at) VALUES (?, ?)",
            (student_id, now_str()))

    def recent(self, limit: int = config.ROLL_CALL_HISTORY_LIMIT) -> list:
        """最近点名记录 [(时间, 姓名), ...]，最新的在前。"""
        rows = self.db.query(
            "SELECT h.called_at, s.name FROM roll_call_history h "
            "LEFT JOIN students s ON s.id = h.student_id "
            "ORDER BY h.id DESC LIMIT ?", (limit,))
        return [(r["called_at"], r["name"] or "（学生已删除）") for r in rows]

    def export_rows(self, limit: int = 500) -> list:
        """导出点名历史数据行（不含表头）：时间,姓名。"""
        rows = self.db.query(
            "SELECT h.called_at, s.name FROM roll_call_history h "
            "LEFT JOIN students s ON s.id = h.student_id "
            "ORDER BY h.id DESC LIMIT ?", (limit,))
        return [[r["called_at"], r["name"] or "（学生已删除）"] for r in rows]
