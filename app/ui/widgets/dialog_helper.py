"""确保所有弹窗始终置顶显示在主窗口中央，避免「弹窗被主窗口挡住、
看起来点不动」的问题（多显示器 / 缩放环境下常见）。

用法：各对话框 __init__ 里调用 setup_dialog(self)。
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog


def setup_dialog(dialog: QDialog) -> None:
    """对话框统一初始化：模态 + 置顶 + 屏幕居中。"""
    dialog.setWindowModality(Qt.ApplicationModal)   # 应用级模态，必须先处理
    dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)  # 始终置顶，防止被主窗挡住
    dialog.setWindowFlag(Qt.WindowContextHelpButtonHint, False)


def center_dialog(dialog: QDialog) -> None:
    """把对话框移动到其父窗口或屏幕中心（show 前调用）。"""
    dialog.adjustSize()
    parent = dialog.parent()
    screen_center = None
    if parent is not None:
        geo = parent.window().frameGeometry()
        center = geo.center()
        dialog.move(max(0, center.x() - dialog.width() // 2),
                    max(0, center.y() - dialog.height() // 2))
        return
    screen = dialog.screen()
    if screen is not None:
        screen_center = screen.availableGeometry().center()
    if screen_center is not None:
        dialog.move(max(0, screen_center.x() - dialog.width() // 2),
                    max(0, screen_center.y() - dialog.height() // 2))


def center_message_boxes(parent: QDialog) -> None:
    """占位：QMessageBox/QFileDialog 默认父窗口居中，一般无需额外处理。"""
    return
