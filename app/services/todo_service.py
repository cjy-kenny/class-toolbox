"""待办事项服务：增删改、完成状态、未完成统计、今日到期查询。"""
from ..models import Todo
from ..utils import AppError, now_str, today_str


class TodoService:
    def __init__(self, db):
        self.db = db

    def _to_model(self, row) -> Todo:
        return Todo(
            id=row["id"],
            title=row["title"],
            content=row["content"] or "",
            due_date=row["due_date"] or "",
            priority=row["priority"] or 2,
            completed=bool(row["completed"]),
            created_at=row["created_at"] or "",
            updated_at=row["updated_at"] or "",
        )

    def list_all(self, filter_mode: str = "all") -> list:
        """按筛选模式返回待办：all / unfinished / finished。

        排序：未完成在前 → 优先级高在前 → 截止日期近在前。
        """
        sql = "SELECT * FROM todos"
        if filter_mode == "unfinished":
            sql += " WHERE completed = 0"
        elif filter_mode == "finished":
            sql += " WHERE completed = 1"
        sql += (" ORDER BY completed ASC, priority ASC, "
                "CASE WHEN due_date IS NULL OR due_date = '' THEN '9999-12-31' "
                "ELSE due_date END ASC, id ASC")
        rows = self.db.query(sql)
        return [self._to_model(r) for r in rows]

    def get(self, todo_id: int) -> Todo | None:
        row = self.db.query_one("SELECT * FROM todos WHERE id = ?", (todo_id,))
        return self._to_model(row) if row else None

    def add(self, todo: Todo) -> int:
        title = todo.title.strip()
        if not title:
            raise AppError("待办标题不能为空。")
        return self.db.execute(
            "INSERT INTO todos (title, content, due_date, priority, completed, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (title, todo.content.strip(), todo.due_date, todo.priority,
             1 if todo.completed else 0, now_str(), now_str()))

    def update(self, todo: Todo) -> None:
        if todo.id is None:
            raise AppError("待办不存在或已被删除，请刷新后重试。")
        title = todo.title.strip()
        if not title:
            raise AppError("待办标题不能为空。")
        self.db.execute(
            "UPDATE todos SET title=?, content=?, due_date=?, priority=?, completed=?, "
            "updated_at=? WHERE id=?",
            (title, todo.content.strip(), todo.due_date, todo.priority,
             1 if todo.completed else 0, now_str(), todo.id))

    def delete(self, todo_id: int) -> None:
        self.db.execute("DELETE FROM todos WHERE id = ?", (todo_id,))

    def set_completed(self, todo_id: int, completed: bool) -> None:
        self.db.execute(
            "UPDATE todos SET completed = ?, updated_at = ? WHERE id = ?",
            (1 if completed else 0, now_str(), todo_id))

    def count_uncompleted(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS c FROM todos WHERE completed = 0")
        return row["c"] if row else 0

    def due_today(self) -> list:
        """今日到期且未完成的待办（用于启动提醒与首页）。"""
        rows = self.db.query(
            "SELECT * FROM todos WHERE completed = 0 AND due_date = ? ORDER BY priority, id",
            (today_str(),))
        return [self._to_model(r) for r in rows]
