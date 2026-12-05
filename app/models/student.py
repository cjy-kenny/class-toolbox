"""学生数据模型。"""
from dataclasses import dataclass


@dataclass
class Student:
    name: str
    student_no: str = ""     # 学号
    gender: str = ""         # 性别：男 / 女 / 空
    group_name: str = ""     # 小组
    active: bool = True      # 是否启用（参与点名与值日轮换）
    note: str = ""           # 备注
    id: int | None = None
    created_at: str = ""
