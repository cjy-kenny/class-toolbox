"""课程表页面：表格展示（行=节次，列=周一至周日），双击编辑科目/教师/教室。"""
from datetime import date

from PySide6.QtCore import Qt
from ..widgets.dialog_helper import setup_dialog
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ... import config
from ...logger import get_logger
from ...services.course_service import CourseService
from ...services.settings_service import SettingsService
from ...utils import write_csv
from ..widgets.toast import Toast
from ..widgets.confirm_dialog import show_error

logger = get_logger("ui.timetable")


class CourseDialog(QDialog):
    """编辑课程单元格：科目 / 教师 / 教室，支持「清空该格」。"""

    def __init__(self, parent, day_name: str, period: int,
                 subject="", teacher="", classroom=""):
        super().__init__(parent)
        self.setWindowTitle(f"编辑课程 · {day_name} 第{period}节")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumWidth(340)
        self.clear_requested = False

        form = QFormLayout(self)
        self.subject_edit = QLineEdit(subject)
        self.teacher_edit = QLineEdit(teacher)
        self.classroom_edit = QLineEdit(classroom)
        form.addRow("科目", self.subject_edit)
        form.addRow("教师", self.teacher_edit)
        form.addRow("教室", self.classroom_edit)

        buttons = QHBoxLayout()
        clear_btn = QPushButton("清空该格")
        clear_btn.setProperty("variant", "danger")
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("variant", "secondary")
        save_btn = QPushButton("保存")
        buttons.addWidget(clear_btn)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        form.addRow(buttons)

        save_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        clear_btn.clicked.connect(self._on_clear)

    def _on_clear(self) -> None:
        self.clear_requested = True
        self.accept()

    def values(self) -> tuple:
        """返回 (科目, 教师, 教室)。"""
        return (self.subject_edit.text().strip(),
                self.teacher_edit.text().strip(),
                self.classroom_edit.text().strip())


class TimetablePage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.service = CourseService(db)
        self.settings = SettingsService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("课程表")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        toolbar = QHBoxLayout()
        hint = QLabel("双击单元格编辑科目 / 教师 / 教室")
        hint.setObjectName("pageHint")
        toolbar.addWidget(hint)
        toolbar.addStretch(1)
        toolbar.addWidget(QLabel("每天节数"))
        self.period_spin = QSpinBox()
        self.period_spin.setRange(config.MIN_PERIOD_COUNT, config.MAX_PERIOD_COUNT)
        self.period_spin.setValue(self.settings.period_count())
        self.period_spin.valueChanged.connect(self._on_period_changed)
        toolbar.addWidget(self.period_spin)
        export_btn = QPushButton("导出 CSV")
        export_btn.setProperty("variant", "secondary")
        toolbar.addWidget(export_btn)
        root.addLayout(toolbar)

        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        root.addWidget(self.table, 1)

        export_btn.clicked.connect(self._on_export)
        self._build_table()

    # ---------- 表格构建与渲染 ----------
    def _build_table(self) -> None:
        """按当前节数设置重建表格骨架，并填充数据。"""
        from datetime import date
        periods = self.settings.period_count()
        headers = ["节次"] + config.WEEKDAY_NAMES
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(periods)
        for p in range(periods):
            item = QTableWidgetItem(f"第{p + 1}节")
            item.setFlags(Qt.ItemIsEnabled)
            item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(p, 0, item)
        self.table.setColumnWidth(0, 70)
        for day in range(1, 8):
            self.table.setColumnWidth(day, 118)
        # 高亮今天的列头（周六周日不标，通常不上课）
        today = date.today()
        if today.weekday() < 5:  # 0=周一 ... 4=周五
            header = self.table.horizontalHeaderItem(today.weekday() + 1)
            if header is not None:
                header.setText(f"★ {config.WEEKDAY_NAMES[today.weekday()]}（今天）")
        self.refresh()

    def refresh(self) -> None:
        try:
            week = self.service.list_week()
        except Exception as exc:
            show_error(self, exc)
            return
        # 同步节数设置（其他地方修改后回到本页也能对齐）
        self.period_spin.blockSignals(True)
        self.period_spin.setValue(self.settings.period_count())
        self.period_spin.blockSignals(False)
        self.table.clearContents()
        today_col = date.today().weekday() + 1 if date.today().weekday() < 5 else -1
        for (day, period), course in week.items():
            if not (1 <= day <= 7) or period < 1 or period > self.table.rowCount():
                continue
            lines = [course.subject] if course.subject else []
            extra = [x for x in (course.teacher, course.classroom) if x]
            if extra:
                lines.append(" @ ".join(extra))
            text = "\n".join(lines)
            if not text:
                continue
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            item.setTextAlignment(Qt.AlignCenter)
            # 今天列的课程用淡蓝底色突出
            if day == today_col:
                item.setBackground(QBrush(QColor("#E7F0FF")))
            self.table.setItem(period - 1, day, item)

    # ---------- 编辑 ----------
    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        if col == 0:  # 「节次」列不可编辑
            return
        day, period = col, row + 1
        day_name = config.WEEKDAY_NAMES[day - 1]
        try:
            course = self.service.get_cell(day, period)
        except Exception as exc:
            show_error(self, exc)
            return
        dialog = CourseDialog(
            self, day_name, period,
            subject=course.subject if course else "",
            teacher=course.teacher if course else "",
            classroom=course.classroom if course else "")
        dialog.exec()
        try:
            if dialog.clear_requested:
                self.service.set_cell(day, period, "", "", "")
                Toast.show_message(self, f"已清空 {day_name} 第{period}节。", "success")
            elif dialog.result() == QDialog.Accepted:
                subject, teacher, classroom = dialog.values()
                self.service.set_cell(day, period, subject, teacher, classroom)
                Toast.show_message(self, "课程已保存。", "success")
            else:
                return  # 取消，不刷新
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_period_changed(self, value: int) -> None:
        """每天节数变化：保存设置并重建表格。"""
        try:
            self.settings.set_period_count(value)
        except Exception as exc:
            show_error(self, exc)
            return
        self._build_table()

    # ---------- 导出 ----------
    def _on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出课程表", "课程表.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            week = self.service.list_week()
            periods = self.table.rowCount()
            header = ["节次"] + config.WEEKDAY_NAMES
            rows = []
            for p in range(1, periods + 1):
                row = [f"第{p}节"]
                for day in range(1, 8):
                    course = week.get((day, p))
                    if course is None:
                        row.append("")
                    else:
                        row.append(" / ".join(
                            x for x in (course.subject, course.teacher, course.classroom) if x))
                rows.append(row)
            write_csv(path, header, rows)
            Toast.show_message(self, "课程表导出成功。", "success")
        except Exception as exc:
            show_error(self, exc)
