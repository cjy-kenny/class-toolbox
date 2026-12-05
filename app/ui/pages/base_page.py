"""页面基类：提供「数据签名」机制，数据没变化时跳过重建表格。

解决自动刷新导致的卡顿/闪烁：refresh_smart() 先取数据签名
（任何可序列化数据内容的 MD5），签名与上次相同则完全不重建表格，
只更新轻量状态；数据真的变了才调用子类的 _do_refresh()。
"""
import hashlib
import json

from PySide6.QtWidgets import QWidget


def data_signature(data) -> str:
    """把任意 Python 数据（列表/字典/模型列表）转成稳定的签名。"""
    try:
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    except (TypeError, ValueError):
        payload = repr(data)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


class SmartRefreshPage(QWidget):
    """带签名刷新的页面基类。

    子类实现 _collect_data()（返回可签名的数据快照）与
    _do_refresh()（真正的重建逻辑）；refresh() 自动判断是否重建。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_signature: str | None = None

    def refresh(self) -> None:
        """对外统一入口：签名变了才重建，否则跳过（零开销）。"""
        try:
            snapshot = self._collect_data()
        except Exception:
            # 取数据失败时交给 _do_refresh 处理错误展示
            self._do_refresh()
            return
        signature = data_signature(snapshot)
        if signature == self._last_signature:
            return  # 数据没变：不重建表格，不丢选中/滚动位置
        self._do_refresh()
        self._last_signature = signature

    def invalidate_refresh(self) -> None:
        """强制下次 refresh 重建（本地刚写入数据后主动调用）。"""
        self._last_signature = None

    # 子类必须实现
    def _collect_data(self):
        raise NotImplementedError

    def _do_refresh(self) -> None:
        raise NotImplementedError
