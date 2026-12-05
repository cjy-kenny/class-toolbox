"""值日表服务：按日查询、增删、按周自动轮换生成、导出。"""
from .. import config
from ..models import DutyAssignment
from ..utils import AppError, parse_date, week_dates_of
from .student_service import StudentService


class DutyService:
    def __init__(self, db):
        self.db = db
        self.students = StudentService(db)

    def _to_model(self, row) -> DutyAssignment:
        keys = row.keys()
        return DutyAssignment(
            id=row["id"],
            duty_date=row["duty_date"],
            student_id=row["student_id"],
            duty_type=row["duty_type"] or "",
            note=row["note"] or "",
            student_name=row["student_name"] if "student_name" in keys else "",
        )

    def list_by_date(self, date_str: str) -> list:
        """某一天的值日安排（联表取学生姓名）。"""
        rows = self.db.query(
            "SELECT d.*, s.name AS student_name FROM duty_assignments d "
            "LEFT JOIN students s ON s.id = d.student_id "
            "WHERE d.duty_date = ? ORDER BY d.id",
            (date_str,))
        return [self._to_model(r) for r in rows]

    def list_range(self, start: str, end: str) -> list:
        """一段日期范围内的值日安排。"""
        rows = self.db.query(
            "SELECT d.*, s.name AS student_name FROM duty_assignments d "
            "LEFT JOIN students s ON s.id = d.student_id "
            "WHERE d.duty_date BETWEEN ? AND ? ORDER BY d.duty_date, d.id",
            (start, end))
        return [self._to_model(r) for r in rows]

    def add(self, assignment: DutyAssignment) -> int:
        if assignment.student_id is None:
            raise AppError("请选择值日学生。")
        if self.db.query_one("SELECT id FROM students WHERE id = ?",
                             (assignment.student_id,)) is None:
            raise AppError("所选学生不存在，请刷新后重试。")
        parse_date(assignment.duty_date)  # 校验日期格式
        return self.db.execute(
            "INSERT INTO duty_assignments (duty_date, student_id, duty_type, note) "
            "VALUES (?, ?, ?, ?)",
            (assignment.duty_date, assignment.student_id,
             assignment.duty_type, assignment.note.strip()))

    def delete(self, assignment_id: int) -> None:
        self.db.execute("DELETE FROM duty_assignments WHERE id = ?", (assignment_id,))

    def clear_range(self, start: str, end: str) -> None:
        self.db.execute(
            "DELETE FROM duty_assignments WHERE duty_date BETWEEN ? AND ?", (start, end))

    def generate_week(self, any_day_in_week, people_per_day: int) -> int:
        """按启用学生顺序轮换生成本周（周一至周日）值日，返回生成条数。

        规则：
        - 日期序号 × 每日人数 连续轮换，保证每个学生尽量均匀；
        - 类型按 卫生/纪律/黑板/其他 循环，且按天错开偏移，避免排班单调；
        - 每个学生一天最多出现一次；学生数少于每日人数时无法避免重复（数据所限）；
        - 生成前会清空本周已有安排（调用方需先向用户确认）。
        """
        if people_per_day < 1:
            raise AppError("每日值日人数至少为 1。")
        students = self.students.list_active()
        if not students:
            raise AppError("没有启用的学生，无法自动生成值日表。请先到「班级名单」添加学生。")
        dates = week_dates_of(any_day_in_week)
        self.clear_range(dates[0].isoformat(), dates[-1].isoformat())
        duty_types = config.DUTY_TYPES
        params = []
        for day_index, d in enumerate(dates):
            for slot in range(people_per_day):
                student = students[(day_index * people_per_day + slot) % len(students)]
                duty_type = duty_types[(slot + day_index) % len(duty_types)]
                params.append((d.isoformat(), student.id, duty_type, ""))
        self.db.execute_many(
            "INSERT INTO duty_assignments (duty_date, student_id, duty_type, note) "
            "VALUES (?, ?, ?, ?)", params)
        return len(params)

    def export_rows(self, start: str, end: str) -> list:
        """导出一段日期范围的值日数据行（不含表头）：日期,星期,姓名,类型,备注。"""
        rows = []
        for a in self.list_range(start, end):
            weekday = config.WEEKDAY_NAMES[parse_date(a.duty_date).weekday()]
            rows.append([a.duty_date, weekday,
                         a.student_name or "（学生已删除）", a.duty_type, a.note])
        return rows
