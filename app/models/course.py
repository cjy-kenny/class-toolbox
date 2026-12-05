"""课程单元格数据模型。"""
from dataclasses import dataclass


@dataclass
class Course:
    day_of_week: int   # 1=周一 ... 7=周日
    period: int        # 第几节（从 1 开始）
    subject: str = ""  # 科目
    teacher: str = ""  # 教师
    classroom: str = ""  # 教室
    id: int | None = None
