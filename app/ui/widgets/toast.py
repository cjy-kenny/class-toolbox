"""轻量提示组件（Toast）：在页面顶部浮现提示信息，停留后自动淡出。"""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

# 类型 -> (样式, 停留时长毫秒)
_STYLES = {
    "info": ("background-color: #2F3B52; color: #FFFFFF;", 2600),
    "success": ("background-color: #2F9E44; color: #FFFFFF;", 2400),
    "error": ("background-color: #E03131; color: #FFFFFF;", 3200),
}


class Toast(QLabel):
    """非阻塞提示条：不影响操作，自动消失。"""

    def __init__(self, parent: QWidget, text: str, kind: str = "info"):
        super().__init__(text, parent)
        style, duration = _STYLES.get(kind, _STYLES["info"])
        self._duration = duration
        self.setStyleSheet(style + " padding: 10px 22px; border-radius: 6px; font-size: 13px;")
        self.adjustSize()
        self._position()

    def _position(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            x = max(10, (parent.width() - self.width()) // 2)
            self.move(x, 16)

    @staticmethod
    def show_message(parent: QWidget, text: str, kind: str = "info") -> None:
        """在 parent 顶部显示提示；parent 一般传当前页面 self。"""
        if parent is None:
            return
        toast = Toast(parent, text, kind)
        toast.show()
        effect = QGraphicsOpacityEffect(toast)
        toast.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", toast)
        animation.setDuration(400)
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.OutCubic)
        animation.finished.connect(toast.deleteLater)

        def _fade_out():
            animation.start()

        QTimer.singleShot(toast._duration, _fade_out)
