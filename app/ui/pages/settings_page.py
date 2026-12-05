"""设置页面：班级名称、数据目录、备份恢复、管理员密码、版本信息。"""
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from ... import config, paths
from ...logger import get_logger
from ...services.backup_service import BackupService
from ...services.settings_service import SettingsService
from ..widgets.confirm_dialog import confirm, require_admin, show_error
from ..widgets.toast import Toast

logger = get_logger("ui.settings")


class SettingsPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.settings = SettingsService(db)
        self.backup_service = BackupService(db)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        title = QLabel("设置")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        # ---------- 班级信息 ----------
        group1 = QGroupBox("班级信息")
        form1 = QFormLayout(group1)
        self.class_name_edit = QLineEdit(self.settings.class_name())
        form1.addRow("班级名称", self.class_name_edit)
        save_btn = QPushButton("保存班级名称")
        save_btn.clicked.connect(self._on_save_class_name)
        form1.addRow("", save_btn)
        root.addWidget(group1)

        # ---------- 数据管理 ----------
        group2 = QGroupBox("数据管理")
        form2 = QFormLayout(group2)
        self.path_label = QLabel(paths.data_dir())
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form2.addRow("数据目录", self.path_label)
        btn_row = QHBoxLayout()
        open_dir_btn = QPushButton("打开数据目录")
        open_dir_btn.setProperty("variant", "secondary")
        backup_btn = QPushButton("备份数据库")
        restore_btn = QPushButton("恢复数据库")
        restore_btn.setProperty("variant", "danger")
        wipe_btn = QPushButton("清空全部数据")
        wipe_btn.setProperty("variant", "danger")
        btn_row.addWidget(open_dir_btn)
        btn_row.addWidget(backup_btn)
        btn_row.addWidget(restore_btn)
        btn_row.addWidget(wipe_btn)
        btn_row.addStretch(1)
        form2.addRow("", btn_row)
        wipe_hint = QLabel("「清空全部数据」会删除名单/课程/值日/倒计时/待办/点名历史（保留班级设置），"
                           "操作前会自动备份，需多重确认。")
        wipe_hint.setObjectName("pageHint")
        wipe_hint.setWordWrap(True)
        form2.addRow("", wipe_hint)
        root.addWidget(group2)

        # ---------- 安全 ----------
        group3 = QGroupBox("安全")
        form3 = QFormLayout(group3)
        self.admin_check = QCheckBox("启用管理员密码（保护删除、恢复、设置等操作）")
        self.admin_check.setChecked(self.settings.admin_enabled())
        self.admin_check.toggled.connect(self._on_admin_toggled)
        form3.addRow(self.admin_check)
        hint = QLabel("密码保存在本机数据库中，仅作简单本地校验，请勿用于高安全场景。")
        hint.setObjectName("pageHint")
        form3.addRow(hint)
        root.addWidget(group3)

        # ---------- 关于 ----------
        group4 = QGroupBox("关于")
        form4 = QFormLayout(group4)
        form4.addRow("版本号", QLabel(f"v{config.APP_VERSION}"))
        db_label = QLabel(paths.db_path())
        db_label.setWordWrap(True)
        db_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form4.addRow("数据库文件", db_label)
        tips = QLabel("快捷键：Ctrl+1~8 切换页面 · F5 刷新当前页 · 点名页空格/回车 = 开始/停止\n"
                      "启动时自动回到上次使用的页面。")
        tips.setObjectName("pageHint")
        tips.setWordWrap(True)
        form4.addRow("", tips)
        root.addWidget(group4)

        root.addStretch(1)

        open_dir_btn.clicked.connect(self._on_open_dir)
        backup_btn.clicked.connect(self._on_backup)
        restore_btn.clicked.connect(self._on_restore)
        wipe_btn.clicked.connect(self._on_wipe_all)

    def refresh(self) -> None:
        """切换到本页时回读设置。"""
        self.class_name_edit.setText(self.settings.class_name())
        self.admin_check.blockSignals(True)
        self.admin_check.setChecked(self.settings.admin_enabled())
        self.admin_check.blockSignals(False)

    # ---------- 班级名称 ----------
    def _on_save_class_name(self) -> None:
        if not require_admin(self, self.settings):
            return
        try:
            self.settings.set_class_name(self.class_name_edit.text())
        except Exception as exc:
            show_error(self, exc)
            return
        Toast.show_message(self, "班级名称已保存。", "success")
        # 同步主窗口侧边栏显示
        win = self.window()
        if hasattr(win, "refresh_header"):
            win.refresh_header()

    # ---------- 数据管理 ----------
    def _on_open_dir(self) -> None:
        try:
            paths.ensure_data_dirs()
        except OSError as exc:
            show_error(self, exc)
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(paths.data_dir()))

    def _on_backup(self) -> None:
        default_path = os.path.join(os.path.expanduser("~"), paths.backup_default_name())
        path, _ = QFileDialog.getSaveFileName(
            self, "备份数据库", default_path, "数据库文件 (*.db)")
        if not path:
            return
        if not path.lower().endswith(".db"):
            path += ".db"
        try:
            self.backup_service.backup(path)
        except Exception as exc:
            show_error(self, exc)
            return
        QMessageBox.information(self, "备份成功", f"数据库已备份到：\n{path}")

    def _on_restore(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择备份文件", "", "数据库文件 (*.db);;所有文件 (*)")
        if not path:
            return
        if not confirm(self, "恢复数据库",
                       "恢复备份将覆盖当前全部数据，\n未备份的修改将无法找回。确定继续吗？",
                       ok_text="恢复", danger=True):
            return
        if not require_admin(self, self.settings):
            return
        try:
            self.backup_service.restore(path)
        except Exception as exc:
            show_error(self, exc)
            return
        QMessageBox.information(
            self, "恢复成功",
            "数据库已恢复。\n\n为保证数据完整，程序将关闭，请重新打开班级工具箱。")
        win = self.window()
        if hasattr(win, "close"):
            win.close()

    # ---------- 管理员密码 ----------
    def _on_wipe_all(self) -> None:
        """清空全部数据：三重确认（危险弹窗 → 输入「清空」→ 管理员密码），
        确认后先自动备份到数据目录，再清空业务数据（设置保留）。"""
        # 第一重：危险确认
        if not confirm(
                self, "清空全部数据",
                "即将删除全部业务数据：\n\n"
                "· 班级名单（含值日、点名历史）\n· 课程表\n· 倒计时事件\n· 待办事项\n\n"
                "班级名称、管理员密码等设置会保留。\n该操作不可撤销，确定继续吗？",
                ok_text="继续", danger=True):
            return
        # 第二重：输入「清空」二字确认（防误触）
        text, ok = QInputDialog.getText(
            self, "再次确认", "请输入「清空」两个字以确认（输入其他内容将取消）：")
        if not ok or text.strip() != "清空":
            Toast.show_message(self, "已取消清空操作。")
            return
        # 管理员密码验证（如启用）
        if not require_admin(self, self.settings):
            return
        # 自动备份：清空前先存一份到数据目录，留后悔药
        backup_path = os.path.join(
            paths.data_dir(),
            f"ClassToolbox_backup_before_wipe_{__import__('datetime').datetime.now():%Y%m%d_%H%M%S}.db")
        try:
            self.backup_service.backup(backup_path)
            total = self.db.wipe_all_data()
        except Exception as exc:
            show_error(self, exc)
            return
        QMessageBox.information(
            self, "清空完成",
            f"已删除 {total} 行数据。\n\n"
            f"清空前的数据已自动备份到：\n{backup_path}\n\n"
            "如需找回，可用「恢复数据库」选择该备份文件。")
        logger.warning("用户执行清空全部数据（%d 行），自动备份：%s", total, backup_path)
        self.refresh()
        # 同步刷新其他页面（它们的签名缓存已失效）
        win = self.window()
        if hasattr(win, "_invalidate_all_pages"):
            win._invalidate_all_pages()

    def _on_admin_toggled(self, checked: bool) -> None:
        """开启时设置密码（两次输入一致）；关闭时直接关闭（已开启则先验证密码）。"""
        if checked:
            password = self._ask_new_password()
            if password is None:
                self._reset_check_state(False)
                return
            try:
                self.settings.set_admin_password(password)
                self.settings.set_admin_enabled(True)
            except Exception as exc:
                show_error(self, exc)
                self._reset_check_state(False)
                return
            Toast.show_message(self, "管理员密码已启用。", "success")
        else:
            # 关闭密码保护前先验证（如已设置过密码）
            if not require_admin(self, self.settings):
                self._reset_check_state(True)
                return
            try:
                self.settings.set_admin_enabled(False)
            except Exception as exc:
                show_error(self, exc)
                return
            Toast.show_message(self, "管理员密码已关闭。")

    def _ask_new_password(self):
        """输入两次密码，一致且非空时返回密码字符串，取消返回 None。"""
        while True:
            text, ok = QInputDialog.getText(
                self, "设置管理员密码", "请输入密码（非空）：", QLineEdit.Password)
            if not ok:
                return None
            if not text.strip():
                QMessageBox.warning(self, "设置管理员密码", "密码不能为空。")
                continue
            text2, ok2 = QInputDialog.getText(
                self, "设置管理员密码", "请再次输入密码确认：", QLineEdit.Password)
            if not ok2:
                return None
            if text != text2:
                QMessageBox.warning(self, "设置管理员密码", "两次输入的密码不一致，请重试。")
                continue
            return text.strip()

    def _reset_check_state(self, checked: bool) -> None:
        """设置中途取消/失败时，恢复复选框状态且不再次触发弹窗。"""
        self.admin_check.blockSignals(True)
        self.admin_check.setChecked(checked)
        self.admin_check.blockSignals(False)
