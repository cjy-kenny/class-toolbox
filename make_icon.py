"""打包前生成 app.ico 图标文件（供 PyInstaller --icon 使用）。

用法：python make_icon.py
依赖 PySide6（build.bat 会先安装 requirements 再执行本脚本）。
生成多分辨率 ICO：蓝色渐变圆角底 + 白色「班」字 + 橙色角标。
"""
import io
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 离屏渲染，无需显示器
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ui.icon import create_app_pixmap  # noqa: E402

SIZES = [16, 24, 32, 48, 64, 128, 256]


def _load_windows_font() -> None:
    """离屏平台可能加载不到系统字体，显式加载 Windows 自带字体文件。

    加载成功后 QFontDatabase 才能用「Microsoft YaHei」渲染「班」字；
    加载失败（非 Windows）时保持默认回退，不影响脚本运行。
    """
    from PySide6.QtGui import QFontDatabase
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",   # 微软雅黑 Bold
        r"C:\Windows\Fonts\msyh.ttc",     # 微软雅黑
        r"C:\Windows\Fonts\simhei.ttf",   # 黑体
    ]
    for font_path in candidates:
        if os.path.exists(font_path):
            font_id = QFontDatabase.addApplicationFont(font_path)
            if font_id >= 0:
                fams = QFontDatabase.applicationFontFamilies(font_id)
                if fams:
                    print("已加载字体：", ", ".join(fams))
                    return
    print("警告：未找到系统中文雅黑字体，图标文字可能退化为方块。")


def _png_bytes(size: int) -> bytes:
    """用 Qt 渲染指定尺寸的图标并导出为 PNG 字节流。"""
    from PySide6.QtCore import QBuffer
    pixmap = create_app_pixmap(size)
    image = pixmap.toImage().convertToFormat(QImage.Format_RGBA8888)
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):  # QIODevice 重载
        raise OSError(f"图标 PNG 渲染失败（size={size}）")
    return bytes(buffer.data())


def make_ico(path: str = "app.ico") -> str:
    """把多尺寸 PNG 打包进 ICO 容器（Vista+ 标准格式）。"""
    app = QApplication.instance() or QApplication(sys.argv)
    _ = app  # 字体渲染需要 QApplication 存在
    _load_windows_font()

    images = [(s, _png_bytes(s)) for s in SIZES]
    header_size = 6 + 16 * len(images)
    out = io.BytesIO()
    out.write(struct.pack("<HHH", 0, 1, len(images)))
    offset = header_size
    for s, png in images:
        out.write(struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32,
                              len(png), offset))
        offset += len(png)
    for _s, png in images:
        out.write(png)
    with open(path, "wb") as f:
        f.write(out.getvalue())
    return path


if __name__ == "__main__":
    print("已生成图标文件：", make_ico("app.ico"))
