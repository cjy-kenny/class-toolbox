"""主窗口：左侧导航 + 右侧 QStackedWidget 页面堆栈。"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QMainWindow, QMessageBox,
                               QStackedWidget, QWidget)

from .. import config
from ..database import Database
from ..logger import get_logger
from ..services.settings_service import SettingsService
from ..services.todo_service import TodoService
from .pages.countdown_page import CountdownPage
from .pages.dashboard_page import DashboardPage
from .pages.duty_page import DutyPage
from .pages.roll_call_page import RollCallPage
from .pages.settings_page import SettingsPage
from .pages.students_page import StudentsPage
from .pages.timetable_page import TimetablePage
from .pages.todo_page import TodoPage
from .sidebar import Sidebar
from .icon import create_app_icon
from .style import STYLE

logger = get_logger("ui.main")

# (图标, 页面标题)；图标为 emoji 字符，使用系统自带字体渲染，无需外部资源
PAGE_DEFS = [
    ("🏠", "首页"),
    ("📋", "班级名单"),
    ("🎲", "随机点名"),
    ("📅", "课程表"),
    ("🧹", "值日表"),
    ("⏰", "倒计时"),
    ("✅", "待办事项"),
    ("⚙️", "设置"),
]


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.settings_service = SettingsService(db)
        self.setWindowTitle(config.APP_NAME)
        self.setWindowIcon(create_app_icon())
        self.resize(1080, 700)
        self.setMinimumSize(960, 620)
        # 启动前先确保窗口在可见屏幕内（Qt 偶发把窗口位置记到屏幕外，
        # 导致程序「打开了却看不到、点不了」）
        self._ensure_on_screen()

        # 页面顺序与 PAGE_DEFS 一一对应
        self.pages = [
            DashboardPage(db),
            StudentsPage(db),
            RollCallPage(db),
            TimetablePage(db),
            DutyPage(db),
            CountdownPage(db),
            TodoPage(db),
            SettingsPage(db),
        ]

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar(PAGE_DEFS)
        self.sidebar.page_selected.connect(self._switch_page)
        layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        for page in self.pages:
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.setStyleSheet(STYLE)
        self.sidebar.set_class_name(self.settings_service.class_name())
        # 恢复上次使用的页面（默认首页）
        last_index = self._last_page_index()
        self.sidebar.select_page(last_index)
        self._switch_page(last_index)
        self._reminder_shown = False

        # 全局快捷键：Ctrl+1..8 切换页面，F5 刷新当前页
        for i in range(len(self.pages)):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self)
            shortcut.activated.connect(lambda idx=i: self._select_and_refresh(idx))
        refresh_shortcut = QShortcut(QKeySequence(Qt.Key_F5), self)
        refresh_shortcut.activated.connect(lambda: self._switch_page(self.stack.currentIndex()))

        # 多实例数据同步：定时刷新当前页（WAL 模式下能看到其他实例的写入）。
        # 各页面带数据签名，内容没变时零重建，因此高频刷新也丝滑。
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.setInterval(3000)
        self._auto_refresh_timer.timeout.connect(self._auto_refresh)
        self._auto_refresh_timer.start()

    def _auto_refresh(self) -> None:
        """定时刷新当前页；点名滚动中或弹窗打开时跳过，避免打断操作。"""
        if self._rolling_guard() or QApplication.activeModalWidget() is not None:
            return
        index = self.stack.currentIndex()
        try:
            self.pages[index].refresh()
        except Exception as exc:
            logger.error("自动刷新页面 %s 失败：%s", index, exc, exc_info=True)

    def _rolling_guard(self) -> bool:
        """点名页滚动中不自动刷新。"""
        page = self.pages[self.stack.currentIndex()]
        return getattr(page, "_rolling", False)

    def _last_page_index(self) -> int:
        """读取上次页面索引（越界/损坏时回退首页）。"""
        try:
            index = int(self.settings_service.get("last_page_index", "0"))
        except (TypeError, ValueError):
            index = 0
        return index if 0 <= index < len(self.pages) else 0

    def _select_and_refresh(self, index: int) -> None:
        """快捷键切页：同步侧边栏选中项并刷新页面。"""
        self.sidebar.select_page(index)
        self._switch_page(index)

    def _ensure_on_screen(self) -> None:
        """把窗口拉回可见屏幕：Qt 偶发把窗口位置恢复到屏幕外
        （如多显示器拔插、分辨率变化后），表现为程序在运行但看不到窗口。
        同时把过大的窗口缩到屏幕可用区域的 90% 以内（适配小屏幕）。"""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        # 小屏适配：窗口超过可用区域 90% 时先缩小（保留最小尺寸约束）
        max_w = int(available.width() * 0.9)
        max_h = int(available.height() * 0.9)
        if self.width() > max_w or self.height() > max_h:
            self.resize(min(self.width(), max_w), min(self.height(), max_h))
        frame = self.frameGeometry()
        # 窗口完全（或大部分）落在屏幕外时，强制移到屏幕中央
        inside = (frame.right() > available.left() + 40
                  and frame.left() < available.right() - 40
                  and frame.bottom() > available.top() + 40
                  and frame.top() < available.bottom() - 40)
        if not inside:
            self.move(available.center().x() - self.width() // 2,
                      available.center().y() - self.height() // 2)
        else:
            # 位置在屏幕内但底部/右侧超出可用区域时，贴边修正；
            # 窗口本身比屏幕还大时，直接贴屏幕左上角
            frame = self.frameGeometry()
            if frame.bottom() > available.bottom() or frame.right() > available.right():
                new_x = self.x()
                new_y = self.y()
                if self.width() >= available.width():
                    new_x = available.left()
                else:
                    new_x = max(available.left(), min(new_x, available.right() - self.width()))
                if self.height() >= available.height():
                    new_y = available.top()
                else:
                    new_y = max(available.top(), min(new_y, available.bottom() - self.height()))
                self.move(new_x, new_y)

    def _switch_page(self, index: int) -> None:
        """切换页面并刷新数据；单页失败不影响主窗口。"""
        self.stack.setCurrentIndex(index)
        # 记住上次使用的页面，下次启动恢复
        try:
            self.settings_service.set("last_page_index", str(index))
        except Exception:
            pass  # 保存失败不影响切换
        page = self.pages[index]
        try:
            page.refresh()
        except Exception as exc:
            logger.error("页面 %s 刷新失败：%s", index, exc, exc_info=True)
            QMessageBox.warning(
                self, "页面加载失败",
                f"页面数据加载失败：{exc}\n详细信息已写入日志。")

    def refresh_header(self) -> None:
        """设置页修改班级名称后同步侧边栏。"""
        self.sidebar.set_class_name(self.settings_service.class_name())

    def _invalidate_all_pages(self) -> None:
        """清空全部数据等重大变更后，失效所有页面的数据签名并刷新当前页。

        各 SmartRefreshPage 的签名缓存若不失效，可能继续显示旧数据。
        """
        for page in self.pages:
            if hasattr(page, "invalidate_refresh"):
                page.invalidate_refresh()
        try:
            self.pages[self.stack.currentIndex()].refresh()
        except Exception as exc:
            logger.error("清空数据后刷新页面失败：%s", exc, exc_info=True)

    def showEvent(self, event):
        super().showEvent(event)
        # 双保险：显示时再校验一次窗口位置（防止恢复旧位置后跑出屏幕）
        self._ensure_on_screen()
        # 首次显示后延迟弹出今日到期待办提醒（P1）
        if not self._reminder_shown:
            self._reminder_shown = True
            QTimer.singleShot(400, self._show_due_todo_reminder)

    def _show_due_todo_reminder(self) -> None:
        """启动提醒：列出今日到期且未完成的待办。"""
        try:
            todos = TodoService(self.db).due_today()
        except Exception as exc:
            logger.error("读取今日到期待办失败：%s", exc, exc_info=True)
            return
        if not todos:
            return
        lines = "\n".join(f"· {t.title}" for t in todos[:8])
        more = f"\n……等共 {len(todos)} 项" if len(todos) > 8 else ""
        QMessageBox.information(
            self, "今日待办提醒",
            f"今日有 {len(todos)} 项待办到期：\n{lines}{more}\n\n可到「待办事项」页面查看详情。")
