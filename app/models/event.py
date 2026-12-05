"""倒计时事件数据模型。"""
from dataclasses import dataclass


@dataclass
class Event:
    title: str
    event_date: str       # YYYY-MM-DD
    event_type: str = ""  # 考试 / 活动 / 班会 / 其他
    note: str = ""
    pinned: bool = False  # 是否置顶
    id: int | None = None
    created_at: str = ""
