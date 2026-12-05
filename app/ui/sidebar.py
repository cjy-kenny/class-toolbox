"""左侧导航栏：应用标题、班级名称、页面导航列表、版本号。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from .. import config


class Sidebar(QFrame):
    """左侧深色导航栏，页面切换通过 page_selected 信号通知主窗口。"""

    page_selected = Signal(int)

    def __init__(self, page_defs: list, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(190)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 18, 0, 12)
        layout.setSpacing(4)

        self.title_label = QLabel(config.APP_NAME)
        self.title_label.setObjectName("appTitle")
        self.title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title_label)

        self.class_label = QLabel("")
        self.class_label.setObjectName("classNameLabel")
        self.class_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.class_label)
        layout.addSpacing(10)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("navList")
        self.nav_list.setCursor(Qt.PointingHandCursor)
        for icon, title in page_defs:
            self.nav_list.addItem(QListWidgetItem(f"{icon}  {title}"))
        self.nav_list.currentRowChanged.connect(self.page_selected.emit)
        layout.addWidget(self.nav_list, 1)

        self.version_label = QLabel(f"v{config.APP_VERSION}")
        self.version_label.setObjectName("versionLabel")
        self.version_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.version_label)

    def set_class_name(self, name: str) -> None:
        self.class_label.setText(name)

    def select_page(self, index: int) -> None:
        """程序化切换页面（不重复触发信号）。"""
        self.nav_list.blockSignals(True)
        self.nav_list.setCurrentRow(index)
        self.nav_list.blockSignals(False)
