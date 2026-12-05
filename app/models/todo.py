"""待办事项数据模型。"""
from dataclasses import dataclass


@dataclass
class Todo:
    title: str
    content: str = ""
    due_date: str = ""    # YYYY-MM-DD，可为空表示无截止日期
    priority: int = 2     # 1 高 / 2 中 / 3 低
    completed: bool = False
    id: int | None = None
    created_at: str = ""
    updated_at: str = ""
