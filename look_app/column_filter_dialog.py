"""表头 Excel 式筛选：排序、搜索、多选值列表（含计数/占比）。"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

_DIALOG_STYLE = """
QDialog {
    background: #ffffff;
}
QLabel {
    color: #334155;
}
QLineEdit {
    min-height: 28px;
    padding: 4px 8px;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    background: #ffffff;
    color: #1e293b;
}
QCheckBox {
    color: #1e293b;
    spacing: 6px;
}
QListWidget {
    border: 1px solid #e2e8f0;
    border-radius: 4px;
    background: #ffffff;
    outline: none;
}
QPushButton {
    min-height: 26px;
    padding: 4px 12px;
    border: 1px solid #94a3b8;
    border-radius: 4px;
    background: #f8fafc;
    color: #1e293b;
}
QPushButton:hover {
    background: #e2e8f0;
    color: #0f172a;
    border-color: #64748b;
}
QPushButton:pressed {
    background: #cbd5e1;
}
QPushButton:checked {
    background: #dbeafe;
    border-color: #3b82f6;
    color: #1d4ed8;
    font-weight: 600;
}
QPushButton[primary="true"] {
    background: #16a34a;
    color: #ffffff;
    border: none;
    min-height: 28px;
    padding: 4px 18px;
}
QPushButton[primary="true"]:hover {
    background: #15803d;
    color: #ffffff;
}
QPushButton[activeSort="true"] {
    background: #dcfce7;
    border-color: #16a34a;
    color: #15803d;
    font-weight: 600;
}
QPushButton[link="true"] {
    color: #16a34a;
    border: none;
    background: transparent;
    padding: 0 4px;
    min-height: 20px;
    font-size: 11px;
}
QPushButton[link="true"]:hover {
    background: #f0fdf4;
    border-radius: 2px;
    color: #15803d;
}
"""


def _place_dialog_near(dlg: QDialog, anchor_global: QPoint) -> None:
    dlg.setAttribute(Qt.WidgetAttribute.WA_Moved, True)
    dlg.adjustSize()
    screen = QApplication.screenAt(anchor_global)
    if screen is None:
        screen = QApplication.primaryScreen()
    avail = screen.availableGeometry() if screen is not None else None
    w = dlg.frameGeometry().width() or dlg.width()
    h = dlg.frameGeometry().height() or dlg.height()
    x = anchor_global.x()
    y = anchor_global.y()
    if avail is not None:
        if x + w > avail.right():
            x = max(avail.left(), avail.right() - w)
        if y + h > avail.bottom():
            y = max(avail.top(), anchor_global.y() - h - 4)
        x = max(avail.left(), min(x, avail.right() - w))
        y = max(avail.top(), min(y, avail.bottom() - h))
    dlg.move(x, y)


@dataclass
class ColumnValueStat:
    value: str
    count: int
    percent: float


def _is_checked_state(state) -> bool:
    if state == Qt.CheckState.Checked:
        return True
    try:
        return int(state) == int(Qt.CheckState.Checked.value)
    except (TypeError, ValueError):
        return False


class _ValueRow(QWidget):
    filter_only = Signal(str)

    def __init__(self, stat: ColumnValueStat, parent=None) -> None:
        super().__init__(parent)
        self._value = stat.value
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 4, 8, 4)
        row.setSpacing(6)
        self._chk = QCheckBox(f"{stat.value} ({stat.count}, {stat.percent:.1f}%)")
        row.addWidget(self._chk, 1)
        self._only = QPushButton("仅此")
        self._only.setProperty("link", True)
        self._only.setFixedSize(40, 22)
        self._only.setToolTip("仅筛选此项")
        self._only.hide()
        self._only.clicked.connect(lambda: self.filter_only.emit(self._value))
        row.addWidget(self._only, 0)

    def enterEvent(self, event) -> None:
        self._only.show()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._only.hide()
        super().leaveEvent(event)

    def is_checked(self) -> bool:
        return self._chk.isChecked()

    def set_checked(self, checked: bool) -> None:
        self._chk.blockSignals(True)
        try:
            self._chk.setChecked(checked)
        finally:
            self._chk.blockSignals(False)

    def value(self) -> str:
        return self._value


class ColumnFilterDialog(QDialog):
    sort_requested = Signal(str)  # asc | desc

    def __init__(
        self,
        parent,
        *,
        column_label: str,
        fetch_values: Callable[[str | None], dict[str, Any]],
        selected: list[str] | None = None,
        sort_direction: str | None = None,
        anchor_global: QPoint | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"筛选 — {column_label}")
        self.resize(420, 500)
        self.setStyleSheet(_DIALOG_STYLE)
        self._anchor_global = anchor_global
        self._fetch = fetch_values
        self._filter_active = bool(selected)
        self._selected = set(selected or [])
        self._items: list[ColumnValueStat] = []
        self._list_sort = "name"  # name | count
        self._row_widgets: list[_ValueRow] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self._btn_asc = QPushButton("升序")
        self._btn_desc = QPushButton("降序")
        self._btn_asc.clicked.connect(lambda: self._request_sort("asc"))
        self._btn_desc.clicked.connect(lambda: self._request_sort("desc"))
        top_row.addWidget(self._btn_asc)
        top_row.addWidget(self._btn_desc)
        top_row.addStretch(1)
        btn_clear = QPushButton("清除筛选")
        btn_clear.setToolTip("取消本列勾选限制，恢复为未筛选（全选）")
        btn_clear.clicked.connect(self._clear_filter_selection)
        top_row.addWidget(btn_clear)
        root.addLayout(top_row)
        self._mark_sort_active(sort_direction)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._search = QLineEdit()
        self._search.setPlaceholderText("搜包含任一关键字，空格分隔")
        self._search.textChanged.connect(self._reload_values)
        search_row.addWidget(self._search, 1)
        self._btn_sort_name = QPushButton("名称↑")
        self._btn_sort_count = QPushButton("计数↓")
        self._btn_sort_name.setCheckable(True)
        self._btn_sort_count.setCheckable(True)
        self._btn_sort_name.setChecked(True)
        self._btn_sort_name.clicked.connect(lambda: self._set_list_sort("name"))
        self._btn_sort_count.clicked.connect(lambda: self._set_list_sort("count"))
        search_row.addWidget(self._btn_sort_name)
        search_row.addWidget(self._btn_sort_count)
        root.addLayout(search_row)

        sel_row = QHBoxLayout()
        sel_row.setSpacing(8)
        self._chk_all = QCheckBox("全选")
        self._chk_all.stateChanged.connect(self._on_select_all_changed)
        sel_row.addWidget(self._chk_all)
        btn_invert = QPushButton("反选")
        btn_invert.clicked.connect(self._invert_selection)
        sel_row.addWidget(btn_invert)
        sel_row.addStretch(1)
        root.addLayout(sel_row)

        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self._list.setSpacing(1)
        root.addWidget(self._list, 1)

        foot = QHBoxLayout()
        foot.addStretch(1)
        btn_ok = QPushButton("确定")
        btn_cancel = QPushButton("取消")
        btn_ok.setProperty("primary", True)
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        foot.addWidget(btn_ok)
        foot.addWidget(btn_cancel)
        root.addLayout(foot)

        self._reload_values()

    def _mark_sort_active(self, direction: str | None) -> None:
        self._btn_asc.setProperty("activeSort", direction == "asc")
        self._btn_desc.setProperty("activeSort", direction == "desc")
        for btn in (self._btn_asc, self._btn_desc):
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._anchor_global is not None:
            anchor = self._anchor_global
            self._anchor_global = None

            def place() -> None:
                _place_dialog_near(self, anchor)

            place()
            QTimer.singleShot(0, place)
        self._resize_list_rows()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._resize_list_rows()

    def _list_row_width(self) -> int:
        vw = self._list.viewport().width()
        return max(280, vw - 4)

    def _resize_list_rows(self) -> None:
        width = self._list_row_width()
        for i in range(self._list.count()):
            item = self._list.item(i)
            row = self._list.itemWidget(item)
            if item is None or row is None:
                continue
            h = max(28, row.sizeHint().height())
            item.setSizeHint(QSize(width, h))
            row.setFixedWidth(width)

    def _request_sort(self, direction: str) -> None:
        self.sort_requested.emit(direction)

    def _clear_filter_selection(self) -> None:
        """取消本列勾选限制，恢复未筛选（全选）状态。"""
        self._filter_active = False
        self._selected.clear()
        self._search.blockSignals(True)
        try:
            self._search.clear()
        finally:
            self._search.blockSignals(False)
        self._reload_values()

    def _update_filter_active_from_rows(self) -> None:
        if not self._row_widgets:
            self._filter_active = False
            return
        n = sum(1 for r in self._row_widgets if r.is_checked())
        self._filter_active = 0 < n < len(self._row_widgets)

    def _set_list_sort(self, mode: str) -> None:
        self._list_sort = mode
        self._btn_sort_name.setChecked(mode == "name")
        self._btn_sort_count.setChecked(mode == "count")
        self._render_list()

    def _collect_checked(self) -> set[str]:
        checked = set(self._selected)
        for row in self._row_widgets:
            if row.is_checked():
                checked.add(row.value())
        return checked

    def _on_select_all_changed(self, state) -> None:
        on = _is_checked_state(state)
        for row in self._row_widgets:
            row.set_checked(on)
        self._update_filter_active_from_rows()

    def _invert_selection(self) -> None:
        for row in self._row_widgets:
            row.set_checked(not row.is_checked())
        self._update_filter_active_from_rows()
        self._sync_select_all_checkbox()

    def _sync_select_all_checkbox(self) -> None:
        self._chk_all.blockSignals(True)
        try:
            if not self._row_widgets:
                self._chk_all.setCheckState(Qt.CheckState.Unchecked)
                return
            n = sum(1 for r in self._row_widgets if r.is_checked())
            if n == 0:
                self._chk_all.setCheckState(Qt.CheckState.Unchecked)
            elif n == len(self._row_widgets):
                self._chk_all.setCheckState(Qt.CheckState.Checked)
            else:
                self._chk_all.setCheckState(Qt.CheckState.PartiallyChecked)
        finally:
            self._chk_all.blockSignals(False)

    def _reload_values(self) -> None:
        checked = self._collect_checked() if self._filter_active else set()
        q = self._search.text().strip() or None
        try:
            data = self._fetch(q)
        except Exception as e:
            QMessageBox.warning(self, "提示", str(e))
            return
        self._items = []
        for raw in data.get("items") or []:
            if isinstance(raw, dict):
                val = str(raw.get("value", "")).strip()
                if not val:
                    continue
                self._items.append(
                    ColumnValueStat(
                        value=val,
                        count=int(raw.get("count") or 0),
                        percent=float(raw.get("percent") or 0),
                    )
                )
            else:
                s = str(raw).strip()
                if s:
                    self._items.append(ColumnValueStat(value=s, count=0, percent=0.0))
        if self._filter_active:
            self._selected = checked
        else:
            self._selected = {item.value for item in self._items}
            self._filter_active = False
        total = int(data.get("total") or len(self._items))
        self._chk_all.setText(f"全选 ({total})")
        self._render_list()

    def _render_list(self) -> None:
        items = list(self._items)
        if self._list_sort == "count":
            items.sort(key=lambda x: (-x.count, x.value))
        else:
            items.sort(key=lambda x: x.value)
        self._list.clear()
        self._row_widgets = []
        width = self._list_row_width()
        for stat in items:
            row = _ValueRow(stat)
            if not self._filter_active:
                row.set_checked(True)
            else:
                row.set_checked(stat.value in self._selected)
            row._chk.stateChanged.connect(self._on_row_check_changed)
            row.filter_only.connect(self._filter_only_one)
            item = QListWidgetItem(self._list)
            h = max(28, row.sizeHint().height())
            item.setSizeHint(QSize(width, h))
            self._list.addItem(item)
            self._list.setItemWidget(item, row)
            row.setFixedWidth(width)
            self._row_widgets.append(row)
        self._sync_select_all_checkbox()

    def _on_row_check_changed(self, _state) -> None:
        self._update_filter_active_from_rows()
        self._sync_select_all_checkbox()

    def _filter_only_one(self, value: str) -> None:
        self._filter_active = True
        for row in self._row_widgets:
            row.set_checked(row.value() == value)
        self.accept()

    def selected_values(self) -> list[str]:
        if not self._filter_active:
            return []
        return [r.value() for r in self._row_widgets if r.is_checked()]
