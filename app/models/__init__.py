"""数据模型包：全部为简单的 dataclass，字段与数据表对应。"""
from .course import Course
from .duty import DutyAssignment
from .event import Event
from .student import Student
from .todo import Todo

__all__ = ["Student", "Course", "DutyAssignment", "Event", "Todo"]
