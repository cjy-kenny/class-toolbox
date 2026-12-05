"""值日安排数据模型。"""
from dataclasses import dataclass


@dataclass
class DutyAssignment:
    duty_date: str        # YYYY-MM-DD
    student_id: int
    duty_type: str = ""   # 卫生 / 纪律 / 黑板 / 其他
    note: str = ""
    id: int | None = None
    student_name: str = ""  # 联表查询得到，仅展示用
