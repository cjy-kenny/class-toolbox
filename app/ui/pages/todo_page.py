"""待办事项页面：新增/编辑/删除、勾选完成、按状态筛选。"""
from PySide6.QtCore import QDate, Qt
from ..widgets.dialog_helper import setup_dialog
from .base_page import SmartRefreshPage
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QMessageBox, QDateEdit)

from ... import config
from ...logger import get_logger
from ...models import Todo
from ...services.todo_service import TodoService
from ...services.settings_service import SettingsService
from ..widgets.confirm_dialog import confirm_delete, require_admin, show_error
from ..widgets.toast import Toast

logger = get_logger("ui.todo")

COLUMNS = ["完成", "标题", "截止日期", "优先级", "内容"]
FILTERS = [("全部", "all"), ("未完成", "unfinished"), ("已完成", "finished")]
PRIORITY_ITEMS = [("高", 1), ("中", 2), ("低", 3)]
_PRIORITY_COLORS = {1: "#E03131", 2: "#E8590C", 3: "#868E96"}


class TodoDialog(QDialog):
    """新增 / 编辑待办弹窗。"""

    def __init__(self, parent=None, todo: Todo | None = None):
        super().__init__(parent)
        self.setWindowTitle("编辑待办" if todo else "新增待办")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumWidth(400)
        self._todo = todo

        form = QFormLayout(self)
        self.title_edit = QLineEdit()
        self.due_check = QCheckBox("设置截止日期")
        self.due_edit = QDateEdit()
        self.due_edit.setCalendarPopup(True)
        self.due_edit.setDisplayFormat("yyyy-MM-dd")
        self.due_edit.setEnabled(False)
        self.due_check.toggled.connect(self.due_edit.setEnabled)
        self.priority_combo = QComboBox()
        for label, _value in PRIORITY_ITEMS:
            self.priority_combo.addItem(label)
        self.content_edit = QPlainTextEdit()
        self.content_edit.setPlaceholderText("详细内容（可选）")
        self.completed_check = QCheckBox("已完成")
        form.addRow("标题 *", self.title_edit)
        form.addRow("", self.due_check)
        form.addRow("截止日期", self.due_edit)
        form.addRow("优先级", self.priority_combo)
        form.addRow("内容", self.content_edit)
        form.addRow("", self.completed_check)

        buttons = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("variant", "secondary")
        save_btn = QPushButton("保存")
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        form.addRow(buttons)
        save_btn.clicked.connect(self._on_save)
        cancel_btn.clicked.connect(self.reject)

        if todo:
            self.title_edit.setText(todo.title)
            if todo.due_date:
                self.due_check.setChecked(True)
                qdate = QDate.fromString(todo.due_date, "yyyy-MM-dd")
                if qdate.isValid():
                    self.due_edit.setDate(qdate)
            index = self.priority_combo.findText(config.PRIORITIES.get(todo.priority, "中"))
            if index >= 0:
                self.priority_combo.setCurrentIndex(index)
            self.content_edit.setPlainText(todo.content)
            self.completed_check.setChecked(todo.completed)

    def _on_save(self) -> None:
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "提示", "标题不能为空。")
            self.title_edit.setFocus()
            return
        self.accept()

    def get_todo(self) -> Todo:
        return Todo(
            title=self.title_edit.text().strip(),
            content=self.content_edit.toPlainText().strip(),
            due_date=self.due_edit.date().toString("yyyy-MM-dd") if self.due_check.isChecked() else "",
            priority=PRIORITY_ITEMS[self.priority_combo.currentIndex()][1],
            completed=self.completed_check.isChecked(),
            id=self._todo.id if self._todo else None)


class TodoPage(SmartRefreshPage):
    def __init__(self, db):
        super().__init__()
        self.service = TodoService(db)
        self.settings_service = SettingsService(db)
        self._loading = False  # 防止刷新时 itemChanged 误触发保存

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("待办事项")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("筛选"))
        self.filter_combo = QComboBox()
        for label, _mode in FILTERS:
            self.filter_combo.addItem(label)
        self.filter_combo.currentIndexChanged.connect(lambda _i: self.refresh())
        toolbar.addWidget(self.filter_combo)
        toolbar.addStretch(1)
        # 快速添加框：输入标题回车即建待办（默认优先级「中」）
        self.quick_edit = QLineEdit()
        self.quick_edit.setPlaceholderText("输入待办标题，回车快速添加…")
        self.quick_edit.setFixedWidth(260)
        self.quick_edit.returnPressed.connect(self._on_quick_add)
        toolbar.addWidget(self.quick_edit)
        add_btn = QPushButton("新增待办")
        edit_btn = QPushButton("编辑")
        edit_btn.setProperty("variant", "secondary")
        del_btn = QPushButton("删除")
        del_btn.setProperty("variant", "danger")
        for btn in (add_btn, edit_btn, del_btn):
            toolbar.addWidget(btn)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.doubleClicked.connect(self._on_edit)
        root.addWidget(self.table, 1)

        hint = QLabel("勾选「完成」列即可标记完成；到期当天的待办会在首页与启动时提醒。双击行可编辑。")
        hint.setObjectName("pageHint")
        root.addWidget(hint)

        add_btn.clicked.connect(self._on_add)
        edit_btn.clicked.connect(self._on_edit)
        del_btn.clicked.connect(self._on_delete)

    # ---------- 数据加载 ----------
    def _collect_data(self):
        mode = FILTERS[self.filter_combo.currentIndex()][1]
        todos = self.service.list_all(mode)
        return (mode, [(t.id, t.title, t.due_date, t.priority, int(t.completed),
                        t.content) for t in todos])

    def _do_refresh(self) -> None:
        mode = FILTERS[self.filter_combo.currentIndex()][1]
        try:
            todos = self.service.list_all(mode)
        except Exception as exc:
            show_error(self, exc)
            return
        self._loading = True
        try:
            self.table.setRowCount(len(todos))
            for r, t in enumerate(todos):
                # 第一列：可勾选的「完成」复选框，携带待办 id
                check_item = QTableWidgetItem()
                check_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled
                                    | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                check_item.setCheckState(Qt.Checked if t.completed else Qt.Unchecked)
                check_item.setData(Qt.UserRole, t.id)
                self.table.setItem(r, 0, check_item)

                due = t.due_date if t.due_date else "—"
                prio = config.PRIORITIES.get(t.priority, "中")
                values = [None, t.title, due, prio, t.content]
                for c in range(1, len(COLUMNS)):
                    item = QTableWidgetItem(values[c])
                    item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                    self.table.setItem(r, c, item)
                title_item = self.table.item(r, 1)
                title_item.setData(Qt.UserRole, t.id)  # 编辑/删除用
                prio_item = self.table.item(r, 3)
                prio_item.setForeground(QColor(_PRIORITY_COLORS.get(t.priority, "#868E96")))
                if t.completed:
                    title_item.setForeground(QColor("#ADB5BD"))
        finally:
            self._loading = False
        self.table.setColumnWidth(0, 50)
        self.table.resizeColumnsToContents()

    def _selected_todo(self) -> Todo | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 1)
        todo_id = item.data(Qt.UserRole) if item else None
        if todo_id is None:
            return None
        try:
            return self.service.get(todo_id)
        except Exception as exc:
            show_error(self, exc)
            return None

    # ---------- 勾选完成 ----------
    def _on_item_changed(self, item) -> None:
        """勾选/取消勾选「完成」列时保存状态。"""
        if self._loading or item.column() != 0:
            return
        todo_id = item.data(Qt.UserRole)
        if todo_id is None:
            return
        completed = item.checkState() == Qt.Checked
        try:
            self.service.set_completed(todo_id, completed)
        except Exception as exc:
            show_error(self, exc)
            self.refresh()
            return
        Toast.show_message(self, "已完成 ✓" if completed else "已标记为未完成。", "success")
        self.refresh()  # 若当前筛选「未完成」，勾选后该行自动移出列表

    # ---------- 操作 ----------
    def _on_quick_add(self) -> None:
        """回车快速添加：标题必填，其余默认（优先级中、无截止日）。"""
        title = self.quick_edit.text().strip()
        if not title:
            return
        try:
            self.service.add(Todo(title=title))
            Toast.show_message(self, f"待办「{title}」已添加。", "success")
        except Exception as exc:
            show_error(self, exc)
            return
        self.quick_edit.clear()
        self.refresh()

    def _on_add(self) -> None:
        dialog = TodoDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.add(dialog.get_todo())
            Toast.show_message(self, "待办已添加。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_edit(self) -> None:
        todo = self._selected_todo()
        if todo is None:
            Toast.show_message(self, "请先选择要编辑的待办。")
            return
        dialog = TodoDialog(self, todo)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.update(dialog.get_todo())
            Toast.show_message(self, "待办已保存。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_delete(self) -> None:
        todo = self._selected_todo()
        if todo is None:
            Toast.show_message(self, "请先选择要删除的待办。")
            return
        if not confirm_delete(self, f"待办「{todo.title}」"):
            return
        if not require_admin(self, self.settings_service):
            return
        try:
            self.service.delete(todo.id)
            Toast.show_message(self, "待办已删除。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()
