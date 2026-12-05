"""代码生成的应用图标（不引用任何外部图片文件）。

提供两种形式：
- QPixmap 版：运行时窗口 / 任务栏图标；
- QIcon（ICO 数据版）：打包时写入 exe 文件图标（build.bat 会先调用
  `python make_icon.py` 在项目根目录生成 app.ico）。
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter,
                           QPen, QPixmap, QRadialGradient)

# 主色调：明亮蓝色渐变 + 白色「班」字 + 橙色角标点缀
_START = QColor("#5B8DEF")
_END = QColor("#3B6BE0")
_ACCENT = QColor("#FFB74D")


def _paint(pixmap: QPixmap) -> None:
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    size = pixmap.width()
    radius = size * 0.22

    # 背景：对角渐变圆角方块
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, _START)
    grad.setColorAt(1.0, _END)
    painter.setBrush(QBrush(grad))
    painter.setPen(QPen(Qt.NoPen))
    painter.drawRoundedRect(0, 0, size, size, radius, radius)

    # 左上高光（径向渐变，增加立体感）
    glow = QRadialGradient(size * 0.3, size * 0.25, size * 0.55)
    glow.setColorAt(0.0, QColor(255, 255, 255, 70))
    glow.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setBrush(QBrush(glow))
    painter.drawRoundedRect(0, 0, size, size, radius, radius)

    # 底部橙色圆点角标（像印章/徽标点缀）
    painter.setBrush(QBrush(_ACCENT))
    r = size * 0.075
    painter.drawEllipse(size * 0.78 - r, size * 0.80 - r, r * 2, r * 2)

    # 主文字「班」
    painter.setPen(QPen(QColor("#FFFFFF")))
    font = QFont("Microsoft YaHei UI", int(size * 0.46))
    font.setBold(True)
    painter.setFont(font)
    # 略微上移抵消字体基线的视觉偏移
    rect = pixmap.rect().adjusted(0, -size * 0.02, 0, -size * 0.02)
    painter.drawText(rect, Qt.AlignCenter, "班")

    painter.end()


def create_app_pixmap(size: int = 64) -> QPixmap:
    """生成指定尺寸的应用图标位图。"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    _paint(pixmap)
    return pixmap


def create_app_icon() -> QIcon:
    """运行时窗口/任务栏图标（多分辨率，缩放显示更清晰）。"""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_pixmap(size))
    return icon


def write_ico_file(path: str = "app.ico") -> str:
    """把图标写成多分辨率 .ico 文件，供 PyInstaller --icon 使用。

    需要已安装 PySide6（build.bat 打包前自动执行本模块）。
    返回写入的文件路径；失败时抛出 OSError。
    """
    # 多分辨率 QIcon 写 ico（PySide6 自带 ico 插件）
    multi = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        multi.addPixmap(create_app_pixmap(size))
    pixmap = multi.pixmap(256, 256)
    if not pixmap.save(path, "ICO"):
        raise OSError(f"图标文件写入失败：{path}")
    return path


if __name__ == "__main__":
    print("已生成图标文件：", write_ico_file("app.ico"))
