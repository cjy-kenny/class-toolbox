"""学生名单服务：增删改查、搜索、CSV 导入导出。"""
from ..models import Student
from ..utils import AppError, now_str

CSV_HEADER = ["姓名", "学号", "性别", "小组", "备注"]

# 导入时第一列出现这些词视为表头行，自动跳过
_HEADER_WORDS = {"姓名", "name", "Name"}


class StudentService:
    def __init__(self, db):
        self.db = db

    def _to_model(self, row) -> Student:
        return Student(
            id=row["id"],
            name=row["name"],
            student_no=row["student_no"] or "",
            gender=row["gender"] or "",
            group_name=row["group_name"] or "",
            active=bool(row["active"]),
            note=row["note"] or "",
            created_at=row["created_at"] or "",
        )

    def list_all(self, keyword: str = "") -> list:
        """按姓名/学号模糊搜索；keyword 为空时返回全部（按名单顺序）。

        搜索词中的 % / \\ 为 SQLite LIKE 通配符，先转义再匹配，
        避免输入 '%' 会命中全部学生。
        """
        sql = "SELECT * FROM students"
        params: list = []
        if keyword.strip():
            sql += " WHERE name LIKE ? ESCAPE '\\' OR IFNULL(student_no, '') LIKE ? ESCAPE '\\'"
            escaped = (keyword.strip()
                       .replace("\\", "\\\\")
                       .replace("%", "\\%")
                       .replace("_", "\\_"))
            kw = f"%{escaped}%"
            params = [kw, kw]
        sql += " ORDER BY id"
        return [self._to_model(r) for r in self.db.query(sql, params)]

    def list_active(self) -> list:
        """全部启用学生（参与点名、值日轮换）。"""
        return [self._to_model(r) for r in self.db.query(
            "SELECT * FROM students WHERE active = 1 ORDER BY id")]

    def get(self, student_id: int) -> Student | None:
        row = self.db.query_one("SELECT * FROM students WHERE id = ?", (student_id,))
        return self._to_model(row) if row else None

    def add(self, student: Student) -> int:
        name = student.name.strip()
        if not name:
            raise AppError("学生姓名不能为空。")
        return self.db.execute(
            "INSERT INTO students (name, student_no, gender, group_name, active, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, student.student_no.strip(), student.gender.strip(),
             student.group_name.strip(), 1 if student.active else 0,
             student.note.strip(), now_str()),
        )

    def update(self, student: Student) -> None:
        if student.id is None:
            raise AppError("学生不存在或已被删除，请刷新后重试。")
        name = student.name.strip()
        if not name:
            raise AppError("学生姓名不能为空。")
        self.db.execute(
            "UPDATE students SET name=?, student_no=?, gender=?, group_name=?, active=?, note=? "
            "WHERE id=?",
            (name, student.student_no.strip(), student.gender.strip(),
             student.group_name.strip(), 1 if student.active else 0,
             student.note.strip(), student.id),
        )

    def delete(self, student_id: int) -> None:
        # 该学生的值日安排、点名历史通过外键级联删除
        self.db.execute("DELETE FROM students WHERE id = ?", (student_id,))

    def import_rows(self, rows: list) -> tuple:
        """导入 CSV 二维行，返回 (成功条数, 错误信息列表)。"""
        ok, errors = 0, []
        for idx, row in enumerate(rows, start=1):
            # 跳过空行与表头行
            if not row or not "".join(row).strip():
                continue
            if row[0].strip() in _HEADER_WORDS:
                continue
            try:
                if not row[0].strip():
                    raise AppError("姓名为空")
                student = Student(
                    name=row[0].strip(),
                    student_no=row[1].strip() if len(row) > 1 else "",
                    gender=row[2].strip() if len(row) > 2 else "",
                    group_name=row[3].strip() if len(row) > 3 else "",
                    note=row[4].strip() if len(row) > 4 else "",
                )
                self.add(student)
                ok += 1
            except AppError as exc:
                errors.append(f"第 {idx} 行：{exc}")
        return ok, errors

    def export_rows(self, students: list) -> list:
        """导出数据行（不含表头）：姓名,学号,性别,小组,状态,备注。"""
        rows = []
        for s in students:
            rows.append([s.name, s.student_no, s.gender, s.group_name,
                         "启用" if s.active else "停用", s.note])
        return rows
