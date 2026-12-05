"""课程表服务：按「星期 + 节次」读写课程单元格。"""
from ..models import Course
from ..utils import AppError

VALID_DAYS = range(1, 8)  # 1=周一 ... 7=周日


class CourseService:
    def __init__(self, db):
        self.db = db

    def _to_model(self, row) -> Course:
        return Course(
            id=row["id"],
            day_of_week=row["day_of_week"],
            period=row["period"],
            subject=row["subject"] or "",
            teacher=row["teacher"] or "",
            classroom=row["classroom"] or "",
        )

    @staticmethod
    def _validate(day_of_week: int, period: int) -> None:
        if day_of_week not in VALID_DAYS:
            raise AppError("星期参数不正确。")
        if period < 1 or period > 20:
            raise AppError("节次参数不正确。")

    def get_cell(self, day_of_week: int, period: int) -> Course | None:
        self._validate(day_of_week, period)
        row = self.db.query_one(
            "SELECT * FROM courses WHERE day_of_week = ? AND period = ?",
            (day_of_week, period))
        return self._to_model(row) if row else None

    def set_cell(self, day_of_week: int, period: int,
                 subject: str, teacher: str, classroom: str) -> None:
        """保存单元格；三个字段都为空时删除该格数据。"""
        self._validate(day_of_week, period)
        subject, teacher, classroom = subject.strip(), teacher.strip(), classroom.strip()
        if not (subject or teacher or classroom):
            self.db.execute(
                "DELETE FROM courses WHERE day_of_week = ? AND period = ?",
                (day_of_week, period))
            return
        # 利用 UNIQUE(day_of_week, period) 执行 upsert
        self.db.execute(
            "INSERT INTO courses (day_of_week, period, subject, teacher, classroom) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(day_of_week, period) DO UPDATE SET "
            "subject=excluded.subject, teacher=excluded.teacher, classroom=excluded.classroom",
            (day_of_week, period, subject, teacher, classroom),
        )

    def list_day(self, day_of_week: int) -> list:
        """某一天的全部课程（按节次排序），用于首页「今日课程」。"""
        rows = self.db.query(
            "SELECT * FROM courses WHERE day_of_week = ? ORDER BY period", (day_of_week,))
        return [self._to_model(r) for r in rows]

    def list_week(self) -> dict:
        """整周课程，返回 {(day_of_week, period): Course} 映射。"""
        result: dict = {}
        for row in self.db.query("SELECT * FROM courses ORDER BY day_of_week, period"):
            course = self._to_model(row)
            result[(course.day_of_week, course.period)] = course
        return result
