"""通用对话框辅助：确认弹窗、删除二次确认、管理员密码验证、统一错误提示。"""
from PySide6.QtWidgets import QInputDialog, QLineEdit, QMessageBox

from ...logger import get_logger
from ...utils import AppError

logger = get_logger("ui.dialogs")


def confirm(parent, title: str, text: str, ok_text: str = "确定", danger: bool = False) -> bool:
    """通用确认框；danger=True 时默认焦点在「取消」，防误触。"""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Question)
    yes = box.addButton(ok_text, QMessageBox.YesRole)
    cancel = box.addButton("取消", QMessageBox.NoRole)
    box.setDefaultButton(cancel if danger else yes)
    box.exec()
    return box.clickedButton() is yes


def confirm_delete(parent, item_desc: str) -> bool:
    """删除操作二次确认。"""
    return confirm(
        parent, "删除确认",
        f"确定要删除{item_desc}吗？\n删除后无法恢复。",
        ok_text="删除", danger=True)


def require_admin(parent, settings_service) -> bool:
    """管理员密码验证。

    未开启密码保护时直接放行；开启后弹窗输入密码，可重试，
    点击取消返回 False（即放弃本次操作）。
    """
    if not settings_service.admin_enabled():
        return True
    while True:
        text, ok = QInputDialog.getText(
            parent, "管理员验证", "该操作需要管理员密码，请输入：", QLineEdit.Password)
        if not ok:
            return False
        if settings_service.verify_admin_password(text):
            return True
        QMessageBox.warning(parent, "管理员验证", "密码错误，请重试或点击取消。")


def show_error(parent, exc: Exception, title: str = "操作失败") -> None:
    """统一错误提示：业务异常（AppError）直接展示中文信息；
    其他异常记录日志后给出通用提示，不吞掉异常。"""
    if isinstance(exc, AppError):
        QMessageBox.warning(parent, title, str(exc))
    else:
        logger.error("界面操作异常：%s", exc, exc_info=True)
        QMessageBox.critical(parent, title, f"发生意外错误：{exc}\n详细信息已写入日志。")
