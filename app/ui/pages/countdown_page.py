"""倒计时页面：事件增删改、置顶/取消置顶、剩余天数展示。"""
from PySide6.QtCore import QDate, Qt
from ..widgets.dialog_helper import setup_dialog
from .base_page import SmartRefreshPage
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QDateEdit,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               )

from ... import config
from ...logger import get_logger
from ...models import Event
from ...services.event_service import EventService
from ...services.settings_service import SettingsService
from ...utils import remaining_days, remaining_text, today_str
from ..widgets.confirm_dialog import confirm_delete, require_admin, show_error
from ..widgets.toast import Toast

logger = get_logger("ui.countdown")

COLUMNS = ["置顶", "标题", "类型", "日期", "剩余", "备注"]


class EventDialog(QDialog):
    """新增 / 编辑倒计时事件弹窗。"""

    def __init__(self, parent=None, event: Event | None = None):
        super().__init__(parent)
        self.setWindowTitle("编辑事件" if event else "新增事件")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumWidth(360)
        self._event = event

        form = QFormLayout(self)
        self.title_edit = QLineEdit()
        self.type_combo = QComboBox()
        self.type_combo.addItems(config.EVENT_TYPES)
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.note_edit = QLineEdit()
        self.pinned_check = QCheckBox("置顶（在首页与列表中优先显示）")
        form.addRow("标题 *", self.title_edit)
        form.addRow("类型", self.type_combo)
        form.addRow("目标日期", self.date_edit)
        form.addRow("备注", self.note_edit)
        form.addRow("", self.pinned_check)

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

        if event:
            self.title_edit.setText(event.title)
            self.type_combo.setCurrentText(event.event_type or "其他")
            qdate = QDate.fromString(event.event_date, "yyyy-MM-dd")
            if qdate.isValid():
                self.date_edit.setDate(qdate)
            self.note_edit.setText(event.note)
            self.pinned_check.setChecked(event.pinned)

    def _on_save(self) -> None:
        if not self.title_edit.text().strip():
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "提示", "标题不能为空。")
            self.title_edit.setFocus()
            return
        self.accept()

    def get_event(self) -> Event:
        return Event(
            title=self.title_edit.text().strip(),
            event_date=self.date_edit.date().toString("yyyy-MM-dd"),
            event_type=self.type_combo.currentText(),
            note=self.note_edit.text().strip(),
            pinned=self.pinned_check.isChecked(),
            id=self._event.id if self._event else None)


class CountdownPage(SmartRefreshPage):
    def __init__(self, db):
        super().__init__()
        self.service = EventService(db)
        self.settings_service = SettingsService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("倒计时")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        toolbar = QHBoxLayout()
        toolbar.addStretch(1)
        add_btn = QPushButton("新增事件")
        edit_btn = QPushButton("编辑")
        edit_btn.setProperty("variant", "secondary")
        pin_btn = QPushButton("置顶 / 取消置顶")
        pin_btn.setProperty("variant", "secondary")
        del_btn = QPushButton("删除")
        del_btn.setProperty("variant", "danger")
        for btn in (add_btn, edit_btn, pin_btn, del_btn):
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
        self.table.doubleClicked.connect(self._on_edit)
        root.addWidget(self.table, 1)

        hint = QLabel("剩余天数 = 目标日期 − 今天；已过期的事件显示「已结束」。双击行可编辑。")
        hint.setObjectName("pageHint")
        root.addWidget(hint)

        add_btn.clicked.connect(self._on_add)
        edit_btn.clicked.connect(self._on_edit)
        pin_btn.clicked.connect(self._on_toggle_pin)
        del_btn.clicked.connect(self._on_delete)

    # ---------- 数据加载 ----------
    def _collect_data(self):
        events = self.service.list_sorted()
        today = today_str()
        return [(e.id, e.title, e.event_type, e.event_date, e.note, int(e.pinned),
                 e.event_date >= today) for e in events]

    def _do_refresh(self) -> None:
        try:
            events = self.service.list_sorted()
        except Exception as exc:
            show_error(self, exc)
            return
        self.table.setRowCount(len(events))
        today = today_str()
        for r, e in enumerate(events):
            expired = e.event_date < today
            values = ["★" if e.pinned else "", e.title,
                      e.event_type or "其他", e.event_date,
                      remaining_text(remaining_days(e.event_date)), e.note]
            for c, v in enumerate(values):
                item = QTableWidgetItem(v)
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r, c, item)
            self.table.item(r, 1).setData(Qt.UserRole, e.id)
            self.table.item(r, 0).setTextAlignment(Qt.AlignCenter)
            # 已过期事件整行置灰
            if expired:
                for c in range(len(COLUMNS)):
                    self.table.item(r, c).setForeground(QColor("#ADB5BD"))
        self.table.setColumnWidth(0, 50)
        self.table.resizeColumnsToContents()

    def _selected_event(self) -> Event | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 1)
        event_id = item.data(Qt.UserRole) if item else None
        if event_id is None:
            return None
        try:
            return self.service.get(event_id)
        except Exception as exc:
            show_error(self, exc)
            return None

    # ---------- 操作 ----------
    def _on_add(self) -> None:
        dialog = EventDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.add(dialog.get_event())
            Toast.show_message(self, "事件添加成功。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_edit(self) -> None:
        event = self._selected_event()
        if event is None:
            Toast.show_message(self, "请先选择要编辑的事件。")
            return
        dialog = EventDialog(self, event)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.update(dialog.get_event())
            Toast.show_message(self, "事件已保存。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_toggle_pin(self) -> None:
        event = self._selected_event()
        if event is None:
            Toast.show_message(self, "请先选择要置顶的事件。")
            return
        try:
            self.service.set_pinned(event.id, not event.pinned)
            Toast.show_message(self, "已取消置顶。" if event.pinned else "已置顶，首页将优先显示。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_delete(self) -> None:
        event = self._selected_event()
        if event is None:
            Toast.show_message(self, "请先选择要删除的事件。")
            return
        if not confirm_delete(self, f"事件「{event.title}」"):
            return
        if not require_admin(self, self.settings_service):
            return
        try:
            self.service.delete(event.id)
            Toast.show_message(self, "事件已删除。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()
