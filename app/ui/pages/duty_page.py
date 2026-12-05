"""值日表页面：按日查看、自动生成本周值日、手动添加/删除、导出本周 CSV。"""
from datetime import date

from PySide6.QtCore import QDate, Qt
from ..widgets.dialog_helper import setup_dialog
from .base_page import SmartRefreshPage
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QDialog,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from ... import config
from ...logger import get_logger
from ...models import DutyAssignment
from ...services.duty_service import DutyService
from ...services.settings_service import SettingsService
from ...utils import parse_date, week_dates_of, write_csv
from ..widgets.confirm_dialog import confirm, confirm_delete, require_admin, show_error
from ..widgets.toast import Toast

logger = get_logger("ui.duty")

COLUMNS = ["学生", "类型", "备注"]


class DutyDialog(QDialog):
    """添加值日弹窗：选择学生、类型、备注。"""

    def __init__(self, parent, students: list, duty_date: str):
        super().__init__(parent)
        self.setWindowTitle(f"添加值日 · {duty_date}")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumWidth(340)
        self._duty_date = duty_date

        form = QFormLayout(self)
        self.student_combo = QComboBox()
        for s in students:
            label = s.name + (f"（{s.student_no}）" if s.student_no else "")
            self.student_combo.addItem(label, s.id)
        self.type_combo = QComboBox()
        self.type_combo.addItems(config.DUTY_TYPES)
        self.note_edit = QLineEdit()
        form.addRow("学生", self.student_combo)
        form.addRow("类型", self.type_combo)
        form.addRow("备注", self.note_edit)

        buttons = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("variant", "secondary")
        save_btn = QPushButton("保存")
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        form.addRow(buttons)
        save_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

    def get_assignment(self) -> DutyAssignment:
        return DutyAssignment(
            duty_date=self._duty_date,
            student_id=self.student_combo.currentData(),
            duty_type=self.type_combo.currentText(),
            note=self.note_edit.text().strip())


class DutyPage(SmartRefreshPage):
    def __init__(self, db):
        super().__init__()
        self.service = DutyService(db)
        self.settings_service = SettingsService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("值日表")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        # 工具栏：日期选择 + 本周范围 + 自动生成 + 增删导出
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("日期"))
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.dateChanged.connect(lambda _qdate: self.refresh())
        toolbar.addWidget(self.date_edit)
        today_btn = QPushButton("今天")
        today_btn.setProperty("variant", "secondary")
        today_btn.setFixedWidth(56)
        today_btn.setToolTip("回到今天并查看当天值日")
        today_btn.clicked.connect(lambda: self.date_edit.setDate(QDate.currentDate()))
        toolbar.addWidget(today_btn)
        self.week_label = QLabel("")
        self.week_label.setObjectName("pageHint")
        toolbar.addWidget(self.week_label)
        toolbar.addStretch(1)
        toolbar.addWidget(QLabel("每日人数"))
        self.people_spin = QSpinBox()
        self.people_spin.setRange(1, 6)
        self.people_spin.setValue(3)
        self.people_spin.setSuffix(" 人")
        toolbar.addWidget(self.people_spin)

        gen_btn = QPushButton("自动生成本周值日")
        add_btn = QPushButton("添加值日")
        add_btn.setProperty("variant", "secondary")
        del_btn = QPushButton("删除")
        del_btn.setProperty("variant", "danger")
        export_btn = QPushButton("导出本周 CSV")
        export_btn.setProperty("variant", "secondary")
        for btn in (gen_btn, add_btn, del_btn, export_btn):
            toolbar.addWidget(btn)
        root.addLayout(toolbar)

        # 当天值日表格
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table, 1)

        hint = QLabel("自动生成按启用学生顺序轮流分配（类型循环：卫生/纪律/黑板/其他），会覆盖本周已有安排。")
        hint.setObjectName("pageHint")
        root.addWidget(hint)

        gen_btn.clicked.connect(self._on_generate)
        add_btn.clicked.connect(self._on_add)
        del_btn.clicked.connect(self._on_delete)
        export_btn.clicked.connect(self._on_export)

    # ---------- 数据加载 ----------
    def _selected_date(self) -> date:
        """当前选择的日期（QDate -> python date）。

        注：PySide6 6.12 起移除了 QDate.toPyDate()，
        统一走「字符串 + parse_date」转换，兼容新旧版本。
        """
        return parse_date(self.date_edit.date().toString("yyyy-MM-dd"))

    def _collect_data(self):
        d = self._selected_date().isoformat()
        duties = self.service.list_by_date(d)
        return [(a.id, a.duty_date, a.student_id, a.duty_type, a.note, a.student_name)
                for a in duties]

    def _do_refresh(self) -> None:
        d = self._selected_date()
        dates = week_dates_of(d)
        self.week_label.setText(f"本周：{dates[0].isoformat()} ~ {dates[-1].isoformat()}")
        try:
            duties = self.service.list_by_date(d.isoformat())
        except Exception as exc:
            show_error(self, exc)
            return
        self.table.setRowCount(len(duties))
        for r, a in enumerate(duties):
            values = [a.student_name or "（学生已删除）", a.duty_type or "其他", a.note]
            for c, v in enumerate(values):
                item = QTableWidgetItem(v)
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r, c, item)
            self.table.item(r, 0).setData(Qt.UserRole, a.id)
        self.table.resizeColumnsToContents()

    # ---------- 操作 ----------
    def _on_generate(self) -> None:
        dates = week_dates_of(self._selected_date())
        ok = confirm(
            self, "自动生成值日",
            f"将按启用学生顺序轮换生成本周（{dates[0].isoformat()} ~ {dates[-1].isoformat()}）"
            f"值日，每天 {self.people_spin.value()} 人。\n已有安排会被覆盖，确定继续吗？")
        if not ok:
            return
        try:
            count = self.service.generate_week(dates[0], self.people_spin.value())
            Toast.show_message(self, f"已生成本周值日，共 {count} 条安排。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_add(self) -> None:
        try:
            students = self.service.students.list_active()
        except Exception as exc:
            show_error(self, exc)
            return
        if not students:
            Toast.show_message(self, "没有启用的学生，请先到「班级名单」添加。", "error")
            return
        dialog = DutyDialog(self, students, self._selected_date().isoformat())
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.add(dialog.get_assignment())
            Toast.show_message(self, "值日安排已添加。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_delete(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            Toast.show_message(self, "请先选择要删除的值日安排。")
            return
        item = self.table.item(row, 0)
        assignment_id = item.data(Qt.UserRole) if item else None
        if assignment_id is None:
            return
        desc = f"值日安排「{item.text()} {self.table.item(row, 1).text()}」"
        if not confirm_delete(self, desc):
            return
        if not require_admin(self, self.settings_service):
            return
        try:
            self.service.delete(assignment_id)
            Toast.show_message(self, "值日安排已删除。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_export(self) -> None:
        dates = week_dates_of(self._selected_date())
        start, end = dates[0].isoformat(), dates[-1].isoformat()
        path, _ = QFileDialog.getSaveFileName(
            self, "导出本周值日表", f"值日表_{start}.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            rows = self.service.export_rows(start, end)
            write_csv(path, ["日期", "星期", "姓名", "类型", "备注"], rows)
            Toast.show_message(self, f"已导出本周值日表（{len(rows)} 条）。", "success")
        except Exception as exc:
            show_error(self, exc)
