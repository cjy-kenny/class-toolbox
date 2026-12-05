"""倒计时事件服务：增删改、置顶、 upcoming 查询。"""
from ..models import Event
from ..utils import AppError, now_str, parse_date, today_str


class EventService:
    def __init__(self, db):
        self.db = db

    def _to_model(self, row) -> Event:
        return Event(
            id=row["id"],
            title=row["title"],
            event_date=row["event_date"],
            event_type=row["event_type"] or "",
            note=row["note"] or "",
            pinned=bool(row["pinned"]),
            created_at=row["created_at"] or "",
        )

    def list_sorted(self) -> list:
        """全部事件：置顶优先，其余按日期从近到远。"""
        rows = self.db.query(
            "SELECT * FROM events ORDER BY pinned DESC, event_date ASC, id ASC")
        return [self._to_model(r) for r in rows]

    def upcoming(self, limit: int = 3) -> list:
        """未来（含今天）的事件，置顶优先，用于首页展示。"""
        rows = self.db.query(
            "SELECT * FROM events WHERE event_date >= ? "
            "ORDER BY pinned DESC, event_date ASC LIMIT ?",
            (today_str(), limit))
        return [self._to_model(r) for r in rows]

    def get(self, event_id: int) -> Event | None:
        row = self.db.query_one("SELECT * FROM events WHERE id = ?", (event_id,))
        return self._to_model(row) if row else None

    def _validate(self, event: Event) -> tuple:
        title = event.title.strip()
        if not title:
            raise AppError("事件标题不能为空。")
        event_date = parse_date(event.event_date).isoformat()
        return title, event_date

    def add(self, event: Event) -> int:
        title, event_date = self._validate(event)
        return self.db.execute(
            "INSERT INTO events (title, event_date, event_type, note, pinned, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (title, event_date, event.event_type, event.note.strip(),
             1 if event.pinned else 0, now_str()))

    def update(self, event: Event) -> None:
        if event.id is None:
            raise AppError("事件不存在或已被删除，请刷新后重试。")
        title, event_date = self._validate(event)
        self.db.execute(
            "UPDATE events SET title=?, event_date=?, event_type=?, note=?, pinned=? "
            "WHERE id=?",
            (title, event_date, event.event_type, event.note.strip(),
             1 if event.pinned else 0, event.id))

    def delete(self, event_id: int) -> None:
        self.db.execute("DELETE FROM events WHERE id = ?", (event_id,))

    def set_pinned(self, event_id: int, pinned: bool) -> None:
        self.db.execute("UPDATE events SET pinned = ? WHERE id = ?",
                        (1 if pinned else 0, event_id))
