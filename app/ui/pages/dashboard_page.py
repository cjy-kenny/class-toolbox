"""首页仪表盘：今日课程、今日值日、最近倒计时、待办概览四张卡片。

数据为空时显示友好提示；任何卡片加载失败不影响其他卡片。
"""
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout

from ... import config
from ...logger import get_logger
from ...services.course_service import CourseService
from ...services.duty_service import DutyService
from ...services.event_service import EventService
from ...services.todo_service import TodoService
from .base_page import SmartRefreshPage
from ...utils import remaining_days, remaining_text, today_str

logger = get_logger("ui.dashboard")


def _card(title: str):
    """创建一张卡片，返回 (卡片, 正文标签)。"""
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    title_label = QLabel(title)
    title_label.setObjectName("cardTitle")
    body = QLabel("")
    body.setWordWrap(True)
    body.setAlignment(Qt.AlignTop | Qt.AlignLeft)
    body.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(title_label)
    layout.addWidget(body, 1)
    return card, body


class DashboardPage(SmartRefreshPage):
    def __init__(self, db):
        super().__init__()
        self.course_service = CourseService(db)
        self.duty_service = DutyService(db)
        self.event_service = EventService(db)
        self.todo_service = TodoService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        weekday = config.WEEKDAY_NAMES[date.today().weekday()]
        title = QLabel(f"今日概览 · {today_str()} {weekday}")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.course_card, self.course_body = _card("今日课程")
        self.duty_card, self.duty_body = _card("今日值日")
        self.event_card, self.event_body = _card("最近倒计时")
        self.todo_card, self.todo_body = _card("待办事项")
        grid.addWidget(self.course_card, 0, 0)
        grid.addWidget(self.duty_card, 0, 1)
        grid.addWidget(self.event_card, 1, 0)
        grid.addWidget(self.todo_card, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        root.addLayout(grid, 1)

    def _collect_data(self):
        """四张卡片的数据快照（用于签名对比，无变化则不重写标签）。"""
        courses = self.course_service.list_day(date.today().isoweekday())
        duties = self.duty_service.list_by_date(today_str())
        events = self.event_service.upcoming(3)
        todos = self.todo_service.list_all("unfinished")
        return (
            [(c.id, c.subject, c.teacher, c.classroom, c.period) for c in courses],
            [(d.id, d.student_id, d.duty_type, d.student_name) for d in duties],
            [(e.id, e.title, e.event_date, int(e.pinned)) for e in events],
            [(t.id, t.title, t.due_date, t.priority, int(t.completed)) for t in todos],
        )

    def refresh(self) -> None:
        """切换到首页时刷新四张卡片（数据签名不变则跳过）。"""
        try:
            snapshot = self._collect_data()
        except Exception:
            self._refresh_courses(); self._refresh_duty()
            self._refresh_events(); self._refresh_todos()
            return
        from .base_page import data_signature
        signature = data_signature(snapshot)
        if signature == self._last_signature:
            return
        self._refresh_courses()
        self._refresh_duty()
        self._refresh_events()
        self._refresh_todos()
        self._last_signature = signature

    def _refresh_courses(self) -> None:
        try:
            courses = self.course_service.list_day(date.today().isoweekday())
        except Exception as exc:
            logger.error("首页今日课程刷新失败：%s", exc, exc_info=True)
            self.course_body.setText("课程数据加载失败，详情见日志。")
            return
        if not courses:
            self.course_body.setText("暂无课程，请到「课程表」添加。")
            return
        lines = []
        for c in courses:
            subject = c.subject or "（未填写科目）"
            extra = " ".join(x for x in (c.teacher, c.classroom) if x)
            lines.append(f"第{c.period}节  {subject}" + (f"（{extra}）" if extra else ""))
        self.course_body.setText("\n".join(lines))

    def _refresh_duty(self) -> None:
        try:
            duties = self.duty_service.list_by_date(today_str())
        except Exception as exc:
            logger.error("首页今日值日刷新失败：%s", exc, exc_info=True)
            self.duty_body.setText("值日数据加载失败，详情见日志。")
            return
        if not duties:
            self.duty_body.setText("今天暂无值日安排。\n可到「值日表」页面自动生成本周值日。")
            return
        self.duty_body.setText("\n".join(
            f"{d.student_name or '？'} · {d.duty_type or '其他'}" for d in duties))

    def _refresh_events(self) -> None:
        try:
            events = self.event_service.upcoming(3)
        except Exception as exc:
            logger.error("首页倒计时刷新失败：%s", exc, exc_info=True)
            self.event_body.setText("倒计时数据加载失败，详情见日志。")
            return
        if not events:
            self.event_body.setText("暂无倒计时事件。\n可到「倒计时」页面添加考试、活动等事件。")
            return
        lines = []
        for e in events:
            pin = "★ " if e.pinned else ""
            lines.append(f"{pin}{e.title}（{e.event_date}）· {remaining_text(remaining_days(e.event_date))}")
        self.event_body.setText("\n".join(lines))

    def _refresh_todos(self) -> None:
        try:
            count = self.todo_service.count_uncompleted()
            todos = self.todo_service.list_all("unfinished")[:5]
        except Exception as exc:
            logger.error("首页待办刷新失败：%s", exc, exc_info=True)
            self.todo_body.setText("待办数据加载失败，详情见日志。")
            return
        if count == 0:
            self.todo_body.setText("太棒了，没有未完成的待办！")
            return
        lines = [f"未完成待办：{count} 项", ""]
        for t in todos:
            due = f"（截止 {t.due_date}）" if t.due_date else ""
            prio = config.PRIORITIES.get(t.priority, "中")
            lines.append(f"[{prio}] {t.title}{due}")
        self.todo_body.setText("\n".join(lines))
