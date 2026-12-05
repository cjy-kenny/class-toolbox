"""班级名单页面：学生增删改查、按姓名/学号搜索、CSV 导入导出。"""
from PySide6.QtCore import Qt
from ..widgets.dialog_helper import setup_dialog
from .base_page import SmartRefreshPage
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from ...logger import get_logger
from ...models import Student
from ...services.settings_service import SettingsService
from ...services.student_service import StudentService
from ...utils import read_csv_rows, write_csv
from ..widgets.confirm_dialog import confirm_delete, require_admin, show_error
from ..widgets.toast import Toast

logger = get_logger("ui.students")

COLUMNS = ["姓名", "学号", "性别", "小组", "状态", "备注"]
EXPORT_HEADER = ["姓名", "学号", "性别", "小组", "状态", "备注"]


class QuickAddDialog(QDialog):
    """快速添加学生：每行一个名字，支持直接粘贴名单。

    可选自动按行数编学号；一行内可用空格补充小组，如「张三 一组」。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("快速添加学生")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumSize(420, 380)

        layout = QVBoxLayout(self)
        tip = QLabel("每行输入一个名字（可直接粘贴整份名单），保存后全部加入：\n"
                     "· 可用空格附加小组，如「张三 一组」\n"
                     "· 勾选「自动编学号」将按顺序填 01、02、03…")
        tip.setObjectName("pageHint")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("张三\n李四\n王五 一组\n…")
        layout.addWidget(self.text_edit, 1)

        row = QHBoxLayout()
        self.auto_no_check = QCheckBox("自动编学号（按已有最大号续编）")
        self.auto_no_check.setChecked(True)
        self.gender_combo = QComboBox()
        self.gender_combo.addItems(["", "男", "女"])
        row.addWidget(self.auto_no_check)
        row.addStretch(1)
        row.addWidget(QLabel("统一性别"))
        row.addWidget(self.gender_combo)
        layout.addLayout(row)

        buttons = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("variant", "secondary")
        save_btn = QPushButton("添加")
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)
        save_btn.clicked.connect(self._on_save)
        cancel_btn.clicked.connect(self.reject)
        save_btn.setDefault(True)

    def _on_save(self) -> None:
        if not self.text_edit.toPlainText().strip():
            QMessageBox.warning(self, "提示", "请先输入至少一个名字。")
            return
        self.accept()

    def parse_names(self) -> list:
        """解析输入：返回 [(姓名, 小组), ...]，自动去重去掉空行。"""
        result, seen = [], set()
        for line in self.text_edit.toPlainText().splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            name = parts[0]
            if name in seen:
                continue
            seen.add(name)
            group = parts[1] if len(parts) > 1 else ""
            result.append((name, group))
        return result

    def auto_numbering(self) -> bool:
        return self.auto_no_check.isChecked()

    def gender(self) -> str:
        return self.gender_combo.currentText()


class StudentDialog(QDialog):
    """新增 / 编辑学生弹窗表单。"""

    def __init__(self, parent=None, student: Student | None = None):
        super().__init__(parent)
        self.setWindowTitle("编辑学生" if student else "新增学生")
        self.setModal(True)
        setup_dialog(self)
        self.setMinimumWidth(360)
        self._student = student

        form = QFormLayout(self)
        self.name_edit = QLineEdit()
        self.no_edit = QLineEdit()
        self.gender_combo = QComboBox()
        self.gender_combo.addItems(["", "男", "女"])
        self.group_edit = QLineEdit()
        self.note_edit = QLineEdit()
        self.active_check = QCheckBox("启用（参与点名与值日轮换）")
        self.active_check.setChecked(True)
        form.addRow("姓名 *", self.name_edit)
        form.addRow("学号", self.no_edit)
        form.addRow("性别", self.gender_combo)
        form.addRow("小组", self.group_edit)
        form.addRow("备注", self.note_edit)
        form.addRow("", self.active_check)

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

        if student:
            self.name_edit.setText(student.name)
            self.no_edit.setText(student.student_no)
            self.gender_combo.setCurrentText(student.gender)
            self.group_edit.setText(student.group_name)
            self.note_edit.setText(student.note)
            self.active_check.setChecked(student.active)

    def _on_save(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "提示", "姓名不能为空。")
            self.name_edit.setFocus()
            return
        self.accept()

    def get_student(self) -> Student:
        """收集表单内容（编辑时保留原 id）。"""
        return Student(
            name=self.name_edit.text().strip(),
            student_no=self.no_edit.text().strip(),
            gender=self.gender_combo.currentText(),
            group_name=self.group_edit.text().strip(),
            note=self.note_edit.text().strip(),
            active=self.active_check.isChecked(),
            id=self._student.id if self._student else None,
        )


class StudentsPage(SmartRefreshPage):
    def __init__(self, db):
        super().__init__()
        self.service = StudentService(db)
        self.settings_service = SettingsService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("班级名单")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        # 工具栏：搜索 + 操作按钮
        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索姓名或学号…")
        self.search_edit.setFixedWidth(220)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh)
        toolbar.addWidget(self.search_edit)
        toolbar.addStretch(1)

        add_btn = QPushButton("新增学生")
        quick_btn = QPushButton("快速添加")
        edit_btn = QPushButton("编辑")
        edit_btn.setProperty("variant", "secondary")
        del_btn = QPushButton("删除")
        del_btn.setProperty("variant", "danger")
        import_btn = QPushButton("导入 CSV")
        import_btn.setProperty("variant", "secondary")
        export_btn = QPushButton("导出 CSV")
        export_btn.setProperty("variant", "secondary")
        for btn in (add_btn, quick_btn, edit_btn, del_btn, import_btn, export_btn):
            toolbar.addWidget(btn)
        root.addLayout(toolbar)

        # 学生表格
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

        hint = QLabel("CSV 导入模板列：姓名,学号,性别,小组,备注（首行为表头会自动跳过；双击行可直接编辑）")
        hint.setObjectName("pageHint")
        root.addWidget(hint)

        add_btn.clicked.connect(self._on_add)
        quick_btn.clicked.connect(self._on_quick_add)
        edit_btn.clicked.connect(self._on_edit)
        del_btn.clicked.connect(self._on_delete)
        import_btn.clicked.connect(self._on_import)
        export_btn.clicked.connect(self._on_export)

    # ---------- 数据加载（SmartRefreshPage 签名刷新） ----------
    def _collect_data(self):
        """取当前搜索词下的数据快照，用于签名对比（无变化则不重建表格）。"""
        keyword = self.search_edit.text()
        students = self.service.list_all(keyword)
        return keyword, [(s.id, s.name, s.student_no, s.gender, s.group_name,
                          s.active, s.note) for s in students]

    def _do_refresh(self) -> None:
        """按当前搜索词重建学生表格（批量填充，关闭重绘防闪烁）。"""
        try:
            students = self.service.list_all(self.search_edit.text())
        except Exception as exc:
            show_error(self, exc)
            return
        # 保留用户当前选中（按学生 id）与滚动位置
        old_item = self.table.item(self.table.currentRow(), 0) if self.table.currentRow() >= 0 else None
        selected_id = old_item.data(Qt.UserRole) if old_item else None
        scroll_pos = self.table.verticalScrollBar().value()

        self.table.setUpdatesEnabled(False)  # 批量填充期间不重绘，消除闪烁
        try:
            self.table.setRowCount(len(students))
            for r, s in enumerate(students):
                values = [s.name, s.student_no, s.gender, s.group_name,
                          "启用" if s.active else "停用", s.note]
                for c, v in enumerate(values):
                    item = QTableWidgetItem(v)
                    item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                    self.table.setItem(r, c, item)
                # 在首行 item 上保存学生 id，供编辑/删除定位
                self.table.item(r, 0).setData(Qt.UserRole, s.id)
                status_item = self.table.item(r, 4)
                status_item.setForeground(QColor("#2F9E44") if s.active else QColor("#ADB5BD"))
            self.table.resizeColumnsToContents()
        finally:
            self.table.setUpdatesEnabled(True)

        # 恢复选中与滚动位置
        if selected_id is not None:
            for r in range(self.table.rowCount()):
                item = self.table.item(r, 0)
                if item and item.data(Qt.UserRole) == selected_id:
                    self.table.selectRow(r)
                    break
        self.table.verticalScrollBar().setValue(scroll_pos)

    def _selected_student(self) -> Student | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        sid = item.data(Qt.UserRole) if item else None
        if sid is None:
            return None
        try:
            return self.service.get(sid)
        except Exception as exc:
            show_error(self, exc)
            return None

    # ---------- 操作 ----------
    def _on_add(self) -> None:
        dialog = StudentDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.add(dialog.get_student())
            Toast.show_message(self, "学生添加成功。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _next_student_no(self) -> str:
        """取现有学号中的最大数字 +1，格式化为两位数；无学号时从 01 开始。"""
        max_no = 0
        for s in self.service.list_all():
            digits = "".join(ch for ch in s.student_no if ch.isdigit())
            if digits:
                max_no = max(max_no, int(digits))
        return f"{max_no + 1:02d}"

    def _on_quick_add(self) -> None:
        """快速添加：每行一个名字，可选自动编学号，一键批量加入。"""
        dialog = QuickAddDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        entries = dialog.parse_names()
        if not entries:
            Toast.show_message(self, "没有读到有效名字。", "error")
            return
        added, failed = 0, []
        for name, group in entries:
            try:
                student = Student(
                    name=name,
                    student_no=self._next_student_no() if dialog.auto_numbering() else "",
                    gender=dialog.gender(),
                    group_name=group,
                )
                self.service.add(student)
                added += 1
            except Exception as exc:
                failed.append(f"{name}：{exc}")
        if failed:
            QMessageBox.warning(self, "部分添加失败",
                                f"成功 {added} 人，失败 {len(failed)} 人：\n"
                                + "\n".join(failed[:10]))
        else:
            Toast.show_message(self, f"已快速添加 {added} 名学生。", "success")
        self.refresh()

    def _on_edit(self) -> None:
        student = self._selected_student()
        if student is None:
            Toast.show_message(self, "请先选择要编辑的学生。")
            return
        dialog = StudentDialog(self, student)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.service.update(dialog.get_student())
            Toast.show_message(self, "学生信息已保存。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_delete(self) -> None:
        student = self._selected_student()
        if student is None:
            Toast.show_message(self, "请先选择要删除的学生。")
            return
        if not confirm_delete(self, f"学生「{student.name}」（其值日与点名记录将一并删除）"):
            return
        if not require_admin(self, self.settings_service):
            return
        try:
            self.service.delete(student.id)
            Toast.show_message(self, f"已删除学生「{student.name}」。", "success")
        except Exception as exc:
            show_error(self, exc)
        self.refresh()

    def _on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择要导入的 CSV 文件", "", "CSV 文件 (*.csv);;所有文件 (*)")
        if not path:
            return
        try:
            rows = read_csv_rows(path)
            ok, errors = self.service.import_rows(rows)
        except Exception as exc:
            show_error(self, exc)
            return
        if ok == 0 and not errors:
            QMessageBox.information(
                self, "导入结果",
                "没有读到可导入的学生数据。\n请确认 CSV 第一列为姓名列，模板：姓名,学号,性别,小组,备注")
            self.refresh()
            return
        if errors:
            detail = "\n".join(errors[:10])
            more = f"\n……共 {len(errors)} 条失败" if len(errors) > 10 else ""
            QMessageBox.warning(self, "导入完成（部分失败）",
                                f"成功导入 {ok} 名学生。\n\n{detail}{more}")
        else:
            Toast.show_message(self, f"成功导入 {ok} 名学生。", "success")
        self.refresh()

    def _on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出学生名单", "学生名单.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            students = self.service.list_all()
            write_csv(path, EXPORT_HEADER, self.service.export_rows(students))
            Toast.show_message(self, f"已导出 {len(students)} 条记录到：\n{path}", "success")
        except Exception as exc:
            show_error(self, exc)
