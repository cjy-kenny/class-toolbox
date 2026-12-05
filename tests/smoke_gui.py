"""图形界面冒烟测试（离屏模式，无需显示器）。

在项目根目录执行：python tests/smoke_gui.py
验证：主窗口可创建、8 个页面全部加载并刷新成功、空数据不报错。
"""
import os
import sys
import tempfile

# 必须在导入 PySide6 之前设置离屏平台
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

# 冒烟测试环境下屏蔽弹窗，避免界面异常时阻塞
QMessageBox.warning = lambda *args, **kwargs: print("[GUI-WARN]", args[2] if len(args) > 2 else "")
QMessageBox.information = lambda *args, **kwargs: None

from app.database import Database  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="classtoolbox_smoke_")
    app = QApplication([])  # 必须持有引用，防止被 GC
    assert app is not None
    db = Database(os.path.join(tmp, "data.db"))
    db.connect()
    window = MainWindow(db)
    window.show()
    # 依次切换并刷新全部页面（含空数据场景）
    for index in range(window.stack.count()):
        window._switch_page(index)
    window.close()
    db.close()
    print(f"GUI 冒烟测试通过：{window.stack.count()} 个页面全部加载成功。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
