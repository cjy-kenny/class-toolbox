"""全局样式表（不引用任何外部图片/字体资源；应用图标见 icon.py）。"""

STYLE = """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimHei", sans-serif; font-size: 13px; }
QMainWindow, QDialog { background: #F5F6FA; }
QWidget { color: #2B2F3A; }

/* ---------- 侧边栏 ---------- */
QFrame#sidebar { background: #2F3B52; border: none; }
QLabel#appTitle { color: #FFFFFF; font-size: 17px; font-weight: bold; background: transparent; }
QLabel#classNameLabel { color: #9FB0CC; font-size: 12px; background: transparent; }
QLabel#versionLabel { color: #6E7F9E; font-size: 11px; background: transparent; }
QListWidget#navList { background: transparent; border: none; color: #C9D2E3; font-size: 14px; outline: 0; }
QListWidget#navList::item { height: 40px; padding-left: 14px; border-radius: 6px; margin: 2px 10px; }
QListWidget#navList::item:hover { background: #3D4C69; }
QListWidget#navList::item:selected { background: #4C6EF5; color: #FFFFFF; }

/* ---------- 页面通用 ---------- */
QLabel#pageTitle { font-size: 18px; font-weight: bold; color: #1F2430; }
QLabel#pageHint { color: #8A93A6; font-size: 12px; }

/* ---------- 卡片 ---------- */
QFrame#card { background: #FFFFFF; border: 1px solid #E3E6EE; border-radius: 8px; }
QLabel#cardTitle { font-size: 14px; font-weight: bold; color: #3B4256; }
QLabel#cardEmpty { color: #9AA3B5; }

/* ---------- 按钮 ---------- */
QPushButton { background: #4C6EF5; color: #FFFFFF; border: none; border-radius: 4px; padding: 6px 14px; min-height: 18px; }
QPushButton:hover { background: #4263EB; }
QPushButton:pressed { background: #3B5BDB; }
QPushButton:disabled { background: #B7C4F5; color: #F2F4FA; }
QPushButton[variant="secondary"] { background: #E9EDF6; color: #3B4256; }
QPushButton[variant="secondary"]:hover { background: #DBE2F0; }
QPushButton[variant="danger"] { background: #E03131; }
QPushButton[variant="danger"]:hover { background: #C92A2A; }

/* ---------- 输入控件 ---------- */
QLineEdit, QComboBox, QSpinBox, QDateEdit, QPlainTextEdit {
  background: #FFFFFF; border: 1px solid #D5DAE6; border-radius: 4px;
  padding: 5px 8px; selection-background-color: #4C6EF5; selection-color: #FFFFFF;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus { border: 1px solid #4C6EF5; }
QComboBox QAbstractItemView { background: #FFFFFF; border: 1px solid #D5DAE6; selection-background-color: #DBE4FF; selection-color: #1F2430; }
QComboBox::drop-down { border: none; width: 22px; }

/* ---------- 分组框 ---------- */
QGroupBox { background: #FFFFFF; border: 1px solid #E3E6EE; border-radius: 8px; margin-top: 12px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 4px; color: #3B4256; font-weight: bold; }

/* ---------- 表格 ---------- */
QTableWidget { background: #FFFFFF; alternate-background-color: #FAFBFD; border: 1px solid #E3E6EE; border-radius: 6px; gridline-color: #EEF0F5; selection-background-color: #DBE4FF; selection-color: #1F2430; }
QHeaderView::section { background: #F1F3F8; color: #3B4256; border: none; border-bottom: 1px solid #E3E6EE; padding: 6px 8px; font-weight: bold; }
QTableCornerButton::section { background: #F1F3F8; border: none; }

/* ---------- 滚动条 ---------- */
QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
QScrollBar::handle:vertical { background: #C9CFDD; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #A9B2C6; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #C9CFDD; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }

/* ---------- 复选框 ---------- */
QCheckBox { spacing: 6px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #B9C0D4; border-radius: 3px; background: #FFFFFF; }
QCheckBox::indicator:hover { border-color: #4C6EF5; }
QCheckBox::indicator:checked { background: #4C6EF5; border-color: #4C6EF5; }
"""
