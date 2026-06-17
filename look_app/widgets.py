from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt, QRect
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import QHeaderView, QStyleOptionViewItem, QTableView

from .filter_header import FilterableHeaderView
from .table_delegate import WrapTextTableDelegate, column_auto_width, wrapped_text_height

FIXED_COLUMN_COLOR = "#f8df72"


class _HeaderAutoFitFilter(QObject):
    """拦截表头双击，避免 Qt 默认对整列 sizeHint 扫描造成卡顿。"""

    def __init__(self, table: "NoCopyTableView") -> None:
        super().__init__(table)
        self._table = table

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.MouseButtonDblClick:
            return False
        hh = self._table.horizontalHeader()
        if hh is None:
            return False
        vp = hh.viewport()
        if watched not in (hh, vp):
            return False
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if watched is hh and vp is not None:
            pos = vp.mapFrom(hh, pos)
        if isinstance(hh, FilterableHeaderView):
            logical = hh.resize_handle_logical_index(pos)
            if logical >= 0:
                self._table._auto_resize_column(logical)
                return True
            return True
        logical = hh.logicalIndexAt(pos)
        if logical >= 0:
            self._table._auto_resize_column(logical)
            return True
        return False


class NoCopyTableView(QTableView):
    """数据表：折叠/全显示两种单元格模式；列宽可自定义；可复制列受白名单限制。"""

    def __init__(
        self,
        parent=None,
        *,
        cell_highlight: str | None = None,
        compact: bool = True,
    ) -> None:
        super().__init__(parent)
        self._copyable_cols: set[int] = set()
        self._cell_highlight = cell_highlight
        self._compact = compact
        self.setItemDelegate(
            WrapTextTableDelegate(self, cell_highlight=cell_highlight, compact=compact)
        )
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectItems)
        self.setAlternatingRowColors(True)
        vh = self.verticalHeader()
        if vh is not None:
            # Fixed：避免 ResizeToContents 在滚动/改列宽时反复全表 sizeHint
            vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            vh.setDefaultSectionSize(28)
            vh.setMinimumSectionSize(24)
        hh = self.horizontalHeader()
        if hh is not None:
            hh.setSectionsClickable(True)
            self._header_filter = _HeaderAutoFitFilter(self)
            hh.installEventFilter(self._header_filter)
            vp = hh.viewport()
            if vp is not None:
                vp.installEventFilter(self._header_filter)
            hh.sectionHandleDoubleClicked.connect(self._on_section_handle_double_clicked)

    def set_copyable_columns(self, col_indices: set[int]) -> None:
        self._copyable_cols = set(col_indices)

    def set_cell_display_mode(self, compact: bool) -> None:
        self._compact = compact
        delegate = self.itemDelegate()
        if isinstance(delegate, WrapTextTableDelegate):
            delegate.set_compact(compact)
        else:
            self.setItemDelegate(
                WrapTextTableDelegate(
                    self,
                    cell_highlight=self._cell_highlight,
                    compact=compact,
                )
            )
        self.setWordWrap(not compact)
        vh = self.verticalHeader()
        if vh is not None:
            vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.viewport().update()

    def _column_width_for_row_layout(self, logical_col: int) -> int:
        w = self.columnWidth(logical_col)
        hh = self.horizontalHeader()
        if hh is not None:
            w = max(w, hh.sectionSize(logical_col))
        return max(w, 48)

    def _on_section_handle_double_clicked(self, logical_index: int) -> None:
        if logical_index >= 0:
            self._auto_resize_column(logical_index)

    def apply_zoom_font(self, font) -> None:
        self.setFont(font)
        hh = self.horizontalHeader()
        if hh is not None:
            hh.setFont(font)

    def set_mark_lookup(self, lookup: Callable[[int, int], str | None] | None) -> None:
        delegate = self.itemDelegate()
        if isinstance(delegate, WrapTextTableDelegate):
            delegate.set_mark_lookup(lookup)

    def refresh_cell_display(self) -> None:
        self.viewport().update()

    def resize_rows_to_contents(self) -> None:
        model = self.model()
        if model is None or model.rowCount() <= 0:
            return
        self.setUpdatesEnabled(False)
        try:
            if not self._compact:
                font = self.font()
                for row in range(model.rowCount()):
                    max_h = 28
                    for col in range(model.columnCount()):
                        idx = model.index(row, col)
                        if not idx.isValid():
                            continue
                        val = model.data(idx, Qt.ItemDataRole.DisplayRole)
                        max_h = max(
                            max_h,
                            wrapped_text_height(
                                "" if val is None else str(val),
                                font,
                                self._column_width_for_row_layout(col),
                            ),
                        )
                    self.setRowHeight(row, max_h)
            else:
                self.resizeRowsToContents()
        finally:
            self.setUpdatesEnabled(True)

    def _auto_resize_column(self, logical_index: int) -> None:
        """双击表头分隔线：按表头与单元格内容自适应列宽（超长内容封顶后换行）。"""
        model = self.model()
        hh = self.horizontalHeader()
        if model is None or hh is None or logical_index < 0:
            return
        header = model.headerData(
            logical_index, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole
        )
        texts: list[str] = []
        for row in range(model.rowCount()):
            idx = model.index(row, logical_index)
            val = model.data(idx, Qt.ItemDataRole.DisplayRole)
            if val is not None:
                texts.append(str(val))
        w = column_auto_width(
            header_text=str(header or ""),
            cell_texts=texts,
            font=self.font(),
            header_font=hh.font(),
            min_w=max(48, hh.minimumSectionSize()),
        )
        hh.resizeSection(logical_index, w)
        self.resize_rows_to_contents()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.matches(QKeySequence.StandardKey.Copy):
            if not self._can_copy_selection():
                event.ignore()
                return
        super().keyPressEvent(event)

    def _can_copy_selection(self) -> bool:
        if not self._copyable_cols:
            return False
        sm = self.selectionModel()
        if sm is None:
            return False
        indexes = list(sm.selectedIndexes())
        if not indexes:
            cur = self.currentIndex()
            if cur.isValid():
                indexes = [cur]
        if not indexes:
            return False
        for idx in indexes:
            if idx.column() not in self._copyable_cols:
                return False
        return True
