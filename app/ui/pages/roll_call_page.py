"""随机点名页面：滚动动画抽人（彩色跳动特效 + 定格放大）、本轮不重复、历史记录导出。"""
import random

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QHBoxLayout,
                               QLabel, QPushButton, QSlider, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ... import config
from ...logger import get_logger
from ...services.roll_call_service import RollCallService
from ...services.settings_service import SettingsService
from ...utils import write_csv
from ..widgets.confirm_dialog import show_error
from ..widgets.toast import Toast

logger = get_logger("ui.roll_call")

# 滚动时随机换的活力色（蓝/紫/青/橙/粉）
_ROLL_COLORS = ["#364FC7", "#7048E8", "#0CA678", "#E8590C", "#D6336C", "#1971C2"]
_IDLE_BG = "#FFFFFF"
_FINAL_BG = "#E7F0FF"   # 定格时淡蓝底


class RollCallPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.service = RollCallService(db)
        self.settings = SettingsService(db)
        self._rolling = False
        self._anim_names: list = []
        self._anim_infos: dict = {}  # name -> 「小组 / 学号」附加信息
        self._tick_count = 0

        # 滚动动画定时器：滚动显示随机姓名，用户点「停止」后定人
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(self.settings.roll_call_interval_ms())
        self._anim_timer.timeout.connect(self._on_anim_tick)

        # 定格特效：停止后弹跳放大再回落（帧驱动：44 → 62 → 52，约 0.5 秒）
        self._pop_frames = (44, 52, 62, 56, 52)
        self._pop_timer = QTimer(self)
        self._pop_timer.setInterval(70)
        self._pop_timer.timeout.connect(self._on_pop_frame)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("随机点名")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        # 大字号姓名显示区
        self.name_label = QLabel("点击「开始点名」")
        self.name_label.setAlignment(Qt.AlignCenter)
        self._apply_name_style(52, "#364FC7", _IDLE_BG)
        self.name_label.setMinimumHeight(180)
        root.addWidget(self.name_label, 2)

        self.status_label = QLabel("按 空格 / 回车 或点「开始点名」即可抽人")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setObjectName("pageHint")
        root.addWidget(self.status_label)

        # 滚动速度调节：滑块 + 说明（滚动中实时生效）
        # 滑块值 = 滚动间隔毫秒数（Qt 滑块不支持反向范围），值越小越快
        speed_row = QHBoxLayout()
        speed_label = QLabel("滚动速度")
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(config.ROLL_CALL_MIN_INTERVAL_MS,
                                   config.ROLL_CALL_MAX_INTERVAL_MS)
        self.speed_slider.setInvertedAppearance(True)  # 视觉上左慢右快
        self.speed_slider.setValue(self._anim_timer.interval())
        self.speed_slider.setFixedWidth(220)
        self.speed_slider.setToolTip("拖动调节滚动快慢，滚动中实时生效")
        self.speed_value_label = QLabel(self._speed_text())
        self.speed_value_label.setObjectName("pageHint")
        speed_row.addStretch(1)
        speed_row.addWidget(speed_label)
        speed_row.addWidget(self.speed_slider)
        speed_row.addWidget(self.speed_value_label)
        speed_row.addStretch(1)
        root.addLayout(speed_row)
        self.speed_slider.valueChanged.connect(self._on_speed_changed)

        # 控制按钮
        controls = QHBoxLayout()
        self.no_repeat_check = QCheckBox("本轮不重复")
        self.no_repeat_check.setChecked(True)
        self.reset_btn = QPushButton("重置本轮")
        self.reset_btn.setProperty("variant", "secondary")
        self.export_btn = QPushButton("导出历史 CSV")
        self.export_btn.setProperty("variant", "secondary")
        self.start_btn = QPushButton("开始点名")
        self.start_btn.setMinimumWidth(130)
        controls.addStretch(1)
        controls.addWidget(self.no_repeat_check)
        controls.addWidget(self.reset_btn)
        controls.addWidget(self.export_btn)
        controls.addWidget(self.start_btn)
        root.addLayout(controls)

        # 历史记录
        hist_title = QLabel("最近点名记录")
        hist_title.setObjectName("cardTitle")
        root.addWidget(hist_title)

        self.history_table = QTableWidget(0, 2)
        self.history_table.setHorizontalHeaderLabels(["时间", "姓名"])
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.history_table, 1)

        self.start_btn.clicked.connect(self._on_start)
        self.reset_btn.clicked.connect(self._on_reset)
        self.export_btn.clicked.connect(self._on_export)
        self.no_repeat_check.toggled.connect(lambda _checked: self._update_status())
        # 快捷键：空格 / 回车 直接开始点名，上课操作更顺手
        start_shortcut = QShortcut(QKeySequence(Qt.Key_Space), self)
        start_shortcut.activated.connect(self._on_start)
        enter_shortcut = QShortcut(QKeySequence(Qt.Key_Return), self)
        enter_shortcut.activated.connect(self._on_start)

    # ---------- 特效辅助 ----------
    def _apply_name_style(self, font_size: int, color: str, bg: str) -> None:
        """按字号/颜色/底色套用姓名显示区样式。"""
        self.name_label.setStyleSheet(
            f"font-size: {font_size}px; font-weight: bold; color: {color}; "
            f"background: {bg}; border: 1px solid #E3E6EE; "
            f"border-radius: 10px; padding: 40px 20px;")

    def _on_pop_frame(self) -> None:
        """定格弹跳：按帧放大/回落字号，播放完自动停止。"""
        if not self._pop_frames:
            self._pop_timer.stop()
            return
        size = self._pop_frames[0]
        self._pop_frames = self._pop_frames[1:]
        self._apply_name_style(size, "#364FC7", _FINAL_BG)

    # ---------- 页面刷新 ----------
    def refresh(self) -> None:
        """切换到本页时刷新状态与历史；不重置本轮（不重复名单保持进行中状态）。

        若滚动仍在进行（用户切走又切回），先停止并定人，避免状态混乱。
        """
        if self._rolling:
            self._stop_roll()
        self._update_status()
        self._load_history()

    def _update_status(self) -> None:
        try:
            total = len(self.service.active_students())
        except Exception as exc:
            show_error(self, exc)
            return
        if not self.service.pool_started():
            text = f"共有 {total} 名启用学生，本轮尚未开始。"
        elif self.no_repeat_check.isChecked():
            text = (f"共有 {total} 名启用学生，本轮剩余 "
                    f"{self.service.remaining_count()} 人未点名。")
        else:
            text = f"共有 {total} 名启用学生。"
        self.status_label.setText(text)

    # ---------- 滚动速度 ----------
    def _speed_text(self) -> str:
        """根据当前间隔给出中文速度描述。"""
        interval = self._anim_timer.interval()
        if interval <= 40:
            return "（很快）"
        if interval <= 80:
            return "（适中）"
        if interval <= 130:
            return "（较慢）"
        return "（慢）"

    def _on_speed_changed(self, value: int) -> None:
        """滑块变化：立即生效并保存到设置（下次启动沿用）。

        滑块值即滚动间隔毫秒数，值越小滚动越快。
        """
        self._anim_timer.setInterval(value)
        self.speed_value_label.setText(self._speed_text())
        try:
            self.settings.set_roll_call_interval_ms(value)
        except Exception as exc:
            show_error(self, exc)

    # ---------- 点名 ----------
    def _on_start(self) -> None:
        """开始 / 停止点名：点一次开始滚动，再点一次停止并选中。"""
        if self._rolling:
            self._stop_roll()
            return
        try:
            students = self.service.active_students()
        except Exception as exc:
            show_error(self, exc)
            return
        if not students:
            Toast.show_message(self, "没有启用的学生，请先到「班级名单」添加并启用。", "error")
            return
        if self.no_repeat_check.isChecked() and self.service.pool_started() \
                and self.service.remaining_count() == 0:
            Toast.show_message(self, "本轮学生已全部点到，请点击「重置本轮」。")
            return
        self._rolling = True
        self._anim_names = [s.name for s in students]
        # 记录姓名 -> 附加信息（小组/学号），选中后展示
        self._anim_infos = {}
        for s in students:
            extras = " ".join(x for x in (s.group_name, s.student_no) if x)
            self._anim_infos[s.name] = extras
        self.start_btn.setText("停止")
        self.reset_btn.setEnabled(False)
        self.status_label.setText("正在随机滚动…再点一次「停止」（或按空格 / 回车）选中")
        self._anim_timer.start()

    def _stop_roll(self) -> None:
        """停止滚动并确定最终人选。"""
        self._anim_timer.stop()
        self._rolling = False
        self.start_btn.setText("开始点名")
        self.reset_btn.setEnabled(True)
        self._finish_call()

    def _on_anim_tick(self) -> None:
        """滚动期间随机切换姓名；每 2 tick 换一次色，兼顾特效与流畅。"""
        if not self._anim_names:
            return
        name = random.choice(self._anim_names)
        self.name_label.setText(name)
        self._tick_count += 1
        if self._tick_count % 2 == 0:   # 换色频率减半，降低样式重算
            color = random.choice(_ROLL_COLORS)
            size = random.choice((52, 56))  # 轻微跳动（两档，减少布局抖动）
            self._apply_name_style(size, color, _IDLE_BG)

    def _finish_call(self) -> None:
        try:
            student = self.service.draw(self.no_repeat_check.isChecked())
            if student is None:
                self.name_label.setText("本轮已点完")
                self.status_label.setText("本轮学生已全部点到，请点击「重置本轮」。")
                Toast.show_message(self, "本轮学生已全部点到，请点击「重置本轮」。")
                return
            self.service.record(student.id)
            self.name_label.setText(student.name)
            # 定格特效：淡蓝底 + 弹跳放大回落
            self._pop_frames = (44, 52, 62, 56, 52)
            self._pop_timer.start()
            # 结果展示：✓ 姓名 · 小组 / 学号（保留在状态行，便于全班看清）
            extras = " ".join(x for x in (student.group_name, student.student_no) if x)
            remaining = self.service.remaining_count()
            total = len(self.service.active_students())
            result = f"✓ 点到「{student.name}」" + (f" · {extras}" if extras else "")
            if self.no_repeat_check.isChecked():
                result += f"　（本轮剩 {remaining}/{total} 人）"
            self.status_label.setText(result)
            self._load_history()
        except Exception as exc:
            show_error(self, exc)

    def _on_reset(self) -> None:
        try:
            self.service.reset_pool()
            Toast.show_message(self, "本轮已重置，可重新开始点名。", "success")
        except Exception as exc:
            show_error(self, exc)
            return
        self._update_status()

    # ---------- 历史记录 ----------
    def _load_history(self) -> None:
        try:
            rows = self.service.recent()
        except Exception as exc:
            show_error(self, exc)
            return
        self.history_table.setRowCount(len(rows))
        for r, (time_str, name) in enumerate(rows):
            for c, v in enumerate((time_str, name)):
                item = QTableWidgetItem(v)
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.history_table.setItem(r, c, item)
        self.history_table.resizeColumnsToContents()

    def _on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出点名历史", "点名历史.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            rows = self.service.export_rows()
            write_csv(path, ["时间", "姓名"], rows)
            Toast.show_message(self, f"已导出 {len(rows)} 条点名记录。", "success")
        except Exception as exc:
            show_error(self, exc)
