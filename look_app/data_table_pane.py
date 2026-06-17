"""数据表区域：固定列、隐藏列、表头右键菜单与筛选。"""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal, QSize
from PySide6.QtGui import QAction, QFont, QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QFrame,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QHeaderView,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

_TABLE_CHROME_STYLE = (
    "QTableView { border: none; outline: none; margin: 0; padding: 0; "
    "gridline-color: #d1d5db; alternate-background-color: #f1f5f9; "
    "background-color: #ffffff; selection-background-color: #bfdbfe; "
    "selection-color: #0f172a; }"
)
_FROZEN_EDGE_STYLE = _TABLE_CHROME_STYLE + (
    " QTableView { border-right: 1px solid #94a3b8; }"
)

from .cell_marks import (
    add_mark_menu,
    apply_cell_mark_persisted,
    apply_row_mark_persisted,
    clear_cell_marks_persisted,
    clear_row_marks_persisted,
    collect_persisted_row_keys,
    deserialize_marks,
    mark_color_for_cell,
    prune_stale_persisted_marks,
    row_key_from_dict,
    serialize_marks,
    split_cell_persist_key,
)
from .column_filter_dialog import ColumnFilterDialog
from .filter_header import FilterableHeaderView
from .table_model import DictTableModel, VisibleSliceTableModel
from .table_delegate import wrapped_text_height
from .widgets import FIXED_COLUMN_COLOR, NoCopyTableView


class _SplitPaneWheelFilter(QObject):
    """固定区无滚动条时，将滚轮事件转给滚动区。"""

    def __init__(self, pane: "DataTablePane", scroll_table: NoCopyTableView) -> None:
        super().__init__(scroll_table)
        self._pane = pane
        self._scroll_table = scroll_table

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.Wheel:
            return False
        vp = self._scroll_table.viewport()
        if vp is None:
            return False
        QApplication.sendEvent(vp, event)
        self._pane._sync_fixed_vertical_position()
        return True


class _SplitViewportSyncFilter(QObject):
    """滚动区 viewport 变化时，将固定区滚到同一行。"""

    def __init__(self, pane: "DataTablePane") -> None:
        super().__init__(pane)
        self._pane = pane

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        et = event.type()
        if et in (QEvent.Type.Wheel, QEvent.Type.Scroll, QEvent.Type.Resize):
            self._pane._sync_fixed_vertical_position()
        return False


class _HeaderMenuFilter(QObject):
    def __init__(self, pane: "DataTablePane", table: NoCopyTableView, *, visible_offset: int) -> None:
        super().__init__(table)
        self._pane = pane
        self._table = table
        self._visible_offset = visible_offset
        self._pending_filter: tuple[int, object] | None = None

    def _header_pos(self, hh, watched: QObject, event: QEvent):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        vp = hh.viewport()
        if watched is vp:
            return pos
        if vp is not None:
            return vp.mapFrom(hh, pos)
        return pos

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        hh = self._table.horizontalHeader()
        if hh is None:
            return False
        vp = hh.viewport()
        if watched not in (hh, vp):
            return False
        et = event.type()
        if et == QEvent.Type.MouseButtonDblClick:
            self._pending_filter = None
            return False
        if et == QEvent.Type.MouseButtonPress:
            btn = event.button()
            if btn == Qt.MouseButton.LeftButton:
                pos = self._header_pos(hh, watched, event)
                if isinstance(hh, FilterableHeaderView):
                    logical = hh.logical_index_at_pos(pos)
                else:
                    logical = hh.logicalIndexAt(pos)
                if logical >= 0:
                    if isinstance(hh, FilterableHeaderView):
                        if hh.is_on_resize_handle(pos):
                            self._pending_filter = None
                            return False
                        if hh.is_filter_button_hit(logical, pos):
                            if self._pane._values_fetcher is not None:
                                vis = self._visible_offset + logical
                                anchor = hh.popup_anchor_global(logical)
                                self._pending_filter = (vis, anchor)
                            return True
                    vis = self._visible_offset + logical
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        self._pane._extend_header_selection(vis)
                    else:
                        self._pane._set_header_selection(vis, vis)
            return False
        if et == QEvent.Type.MouseButtonRelease:
            if event.button() != Qt.MouseButton.LeftButton:
                return False
            pending = self._pending_filter
            if pending is None:
                return False
            pos = self._header_pos(hh, watched, event)
            if not isinstance(hh, FilterableHeaderView):
                self._pending_filter = None
                return False
            logical = hh.logical_index_at_pos(pos)
            vis, anchor = pending
            self._pending_filter = None
            if logical >= 0 and hh.is_filter_button_hit(logical, pos):
                if vis == self._visible_offset + logical and self._pane._values_fetcher is not None:
                    self._pane._open_filter_dialog(vis, anchor_global=anchor)
                    return True
            return False
        if et == QEvent.Type.ContextMenu:
            pos = self._header_pos(hh, watched, event)
            if isinstance(hh, FilterableHeaderView):
                logical = hh.logical_index_at_pos(pos)
            else:
                logical = hh.logicalIndexAt(pos)
            if logical < 0:
                return False
            vis = self._visible_offset + logical
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if self._pane._header_sel_start is not None:
                    self._pane._extend_header_selection(vis)
                else:
                    self._pane._set_header_selection(vis, vis)
            else:
                self._pane._set_header_selection(vis, vis)
            self._pane._show_header_menu(self._table.mapToGlobal(pos), vis)
            return True
        return False


class _BodyMarkFilter(QObject):
    def __init__(self, pane: "DataTablePane", table: NoCopyTableView) -> None:
        super().__init__(table)
        self._pane = pane
        self._table = table
        table.viewport().installEventFilter(self)
        vh = table.verticalHeader()
        if vh is not None:
            vh.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.ContextMenu:
            return False
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if watched is self._table.viewport():
            self._pane._show_cell_mark_menu(self._table, self._table.viewport().mapToGlobal(pos))
            return True
        vh = self._table.verticalHeader()
        if watched is vh:
            row = vh.logicalIndexAt(pos)
            self._pane._show_row_mark_menu(self._table, row, vh.mapToGlobal(pos))
            return True
        return False


class DataTablePane(QWidget):
    layout_changed = Signal()
    filters_changed = Signal()
    sort_changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._settings_key = ""
        self._marks_settings_key = ""
        self._settings = None
        self._source: DictTableModel | None = None
        self._field_names: list[str] = []
        self._header_labels: dict[str, str] = {}
        self._hidden_fields: set[str] = set()
        self._fixed_through_field: str | None = None
        self._header_filters: dict[str, list[str]] = {}
        self._sort_column: str | None = None
        self._sort_direction: str | None = None
        self._column_widths: dict[str, int] = {}
        self._copyable_fields: set[str] = set()
        self._header_sel_start: int | None = None
        self._header_sel_end: int | None = None
        self._values_fetcher: Callable[[str, str | None], dict[str, Any]] | None = None
        self._mark_keys_validator: Callable[[list[str]], list[str]] | None = None
        self._layout_busy = False
        self._compact_display = True
        self._zoom_percent = 100
        self._base_font: QFont | None = None
        self._pk_columns: list[str] = []
        self._persist_row_marks: dict[str, str] = {}
        self._persist_cell_marks: dict[str, str] = {}
        self._row_marks: dict[int, str] = {}
        self._cell_marks: dict[tuple[int, int], str] = {}

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(0)

        self._content = QWidget()
        self._root = QHBoxLayout(self._content)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        self._scene = QGraphicsScene(self)
        self._proxy = self._scene.addWidget(self._content)
        self._view = QGraphicsView(self._scene, self)
        self._view.setFrameShape(QFrame.Shape.NoFrame)
        self._view.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._outer.addWidget(self._view)

        self._single_table = self._make_table(cell_highlight=None)
        self._fixed_table = self._make_table(cell_highlight=None)
        self._scroll_table = self._make_table(cell_highlight=None)
        self._scroll_disconnect: Callable[[], None] | None = None
        self._scroll_sync_busy = False

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_layout)

        self._marks_save_timer = QTimer(self)
        self._marks_save_timer.setSingleShot(True)
        self._marks_save_timer.timeout.connect(self._save_marks)

        self._marks_prune_timer = QTimer(self)
        self._marks_prune_timer.setSingleShot(True)
        self._marks_prune_timer.timeout.connect(self._prune_stale_marks)

        self._root.addWidget(self._single_table, 1)
        self._fixed_table.hide()
        self._scroll_table.hide()
        QTimer.singleShot(0, self._sync_zoom_viewport)

    def _make_table(self, *, cell_highlight: str | None) -> NoCopyTableView:
        tv = NoCopyTableView(self._content, cell_highlight=cell_highlight, compact=self._compact_display)
        tv.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        old_hh = tv.horizontalHeader()
        auto_fit = getattr(tv, "_header_filter", None)
        hh = FilterableHeaderView(Qt.Orientation.Horizontal, tv)
        hh.setStretchLastSection(False)
        hh.setDefaultSectionSize(128)
        hh.setMinimumSectionSize(48)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.sectionResized.connect(self._on_section_resized)
        if auto_fit is not None:
            if old_hh is not None:
                old_hh.removeEventFilter(auto_fit)
                vp_old = old_hh.viewport()
                if vp_old is not None:
                    vp_old.removeEventFilter(auto_fit)
            hh.installEventFilter(auto_fit)
            vp = hh.viewport()
            if vp is not None:
                vp.installEventFilter(auto_fit)
        hh.sectionHandleDoubleClicked.connect(tv._on_section_handle_double_clicked)
        tv.setHorizontalHeader(hh)
        return tv

    def bind_settings(self, settings, key: str) -> None:
        self._settings = settings
        self._settings_key = key

    def bind_marks_settings(self, settings, key: str) -> None:
        self._settings = settings
        self._marks_settings_key = key
        self.load_marks()

    def set_row_key_columns(self, pk_columns: list[str]) -> None:
        self._pk_columns = list(pk_columns)
        self.sync_runtime_marks()

    def set_values_fetcher(self, fetcher: Callable[[str, str | None], dict[str, Any]] | None) -> None:
        self._values_fetcher = fetcher
        self._update_filter_header_indicators()

    def set_mark_keys_validator(
        self,
        validator: Callable[[list[str]], list[str]] | None,
    ) -> None:
        self._mark_keys_validator = validator
        self.schedule_prune_stale_marks()

    def set_source_model(self, model: DictTableModel) -> None:
        self._source = model
        self._rebuild_tables()

    def load_marks(self) -> None:
        if not self._settings or not self._marks_settings_key:
            self._persist_row_marks.clear()
            self._persist_cell_marks.clear()
            self.sync_runtime_marks()
            return
        raw = self._settings.value(self._marks_settings_key)
        row_marks, cell_marks = deserialize_marks(str(raw) if raw else None)
        self._persist_row_marks = row_marks
        self._persist_cell_marks = cell_marks
        self.sync_runtime_marks()
        self.schedule_prune_stale_marks()

    def schedule_prune_stale_marks(self) -> None:
        if not self._mark_keys_validator:
            return
        if not collect_persisted_row_keys(
            row_marks=self._persist_row_marks,
            cell_marks=self._persist_cell_marks,
        ):
            return
        self._marks_prune_timer.start(800)

    def _prune_stale_marks(self) -> None:
        if not self._mark_keys_validator:
            return
        keys = sorted(
            collect_persisted_row_keys(
                row_marks=self._persist_row_marks,
                cell_marks=self._persist_cell_marks,
            )
        )
        if not keys:
            return
        try:
            existing = set(self._mark_keys_validator(keys))
        except Exception:
            return
        stale = set(keys) - existing
        if not prune_stale_persisted_marks(
            stale,
            row_marks=self._persist_row_marks,
            cell_marks=self._persist_cell_marks,
        ):
            return
        self.sync_runtime_marks()
        self.schedule_save_marks()

    def persist_marks(self) -> None:
        self._marks_save_timer.stop()
        self._save_marks()

    def schedule_save_marks(self) -> None:
        self._marks_save_timer.start(300)

    def _save_marks(self) -> None:
        if not self._settings or not self._marks_settings_key:
            return
        payload = serialize_marks(
            row_marks=self._persist_row_marks,
            cell_marks=self._persist_cell_marks,
        )
        self._settings.setValue(self._marks_settings_key, payload)

    def sync_runtime_marks(self) -> None:
        self._row_marks.clear()
        self._cell_marks.clear()
        if self._source is None:
            self._refresh_mark_display()
            return

        field_to_idx = {name: idx for idx, name in enumerate(self._field_names)}
        row_key_to_idx: dict[str, int] = {}
        for row in range(self._source.rowCount()):
            row_key = self._row_key_for_index(row)
            if row_key:
                row_key_to_idx[row_key] = row

        for row_key, color in self._persist_row_marks.items():
            row_idx = row_key_to_idx.get(row_key)
            if row_idx is not None:
                self._row_marks[row_idx] = color

        for persist_key, color in self._persist_cell_marks.items():
            parsed = split_cell_persist_key(persist_key)
            if parsed is None:
                continue
            row_key, field = parsed
            row_idx = row_key_to_idx.get(row_key)
            col_idx = field_to_idx.get(field)
            if row_idx is not None and col_idx is not None:
                self._cell_marks[(row_idx, col_idx)] = color

        self._refresh_mark_display()

    def set_field_labels(self, field_names: list[str], header_labels: dict[str, str]) -> None:
        self._field_names = list(field_names)
        self._header_labels = dict(header_labels)
        self._rebuild_tables()

    def load_layout(self) -> None:
        if not self._settings or not self._settings_key:
            return
        raw = self._settings.value(self._settings_key)
        if not raw:
            return
        try:
            data = json.loads(str(raw))
        except (json.JSONDecodeError, TypeError):
            return
        hidden = data.get("hidden") or []
        self._hidden_fields = {str(x) for x in hidden if str(x)}
        ft = str(data.get("fixed_through") or "").strip()
        self._fixed_through_field = ft or None
        widths = data.get("widths") or {}
        if isinstance(widths, dict):
            self._column_widths = {str(k): int(v) for k, v in widths.items() if str(k)}
        self._rebuild_tables()

    def _save_layout(self) -> None:
        if not self._settings or not self._settings_key:
            return
        payload = {
            "hidden": sorted(self._hidden_fields),
            "fixed_through": self._fixed_through_field or "",
            "widths": self._column_widths,
        }
        self._settings.setValue(self._settings_key, json.dumps(payload, ensure_ascii=False))

    def schedule_save_layout(self) -> None:
        self._save_timer.start(450)

    def hidden_hint_text(self) -> str:
        if not self._hidden_fields:
            return ""
        labels: list[str] = []
        for name in self._field_names:
            if name in self._hidden_fields:
                labels.append(self._header_labels.get(name, name))
        if not labels:
            return ""
        return f"【{'、'.join(labels)}列已被隐藏】"

    def column_filters_for_api(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for col, vals in self._header_filters.items():
            clean = [str(v).strip() for v in vals if str(v).strip()]
            if clean:
                out.append({"column": col, "mode": "in", "values": clean})
        return out

    def clear_header_filters(self) -> None:
        self._header_filters.clear()
        self._sort_column = None
        self._sort_direction = None
        self._update_filter_header_indicators()

    def sort_for_api(self) -> tuple[str | None, str | None]:
        return self._sort_column, self._sort_direction

    def set_copyable_fields(self, names: set[str]) -> None:
        self._copyable_fields = set(names)
        self._apply_copyable()

    def setUpdatesEnabled(self, enabled: bool) -> None:
        self._single_table.setUpdatesEnabled(enabled)
        self._fixed_table.setUpdatesEnabled(enabled)
        self._scroll_table.setUpdatesEnabled(enabled)

    def resize_all_rows(self) -> None:
        if self._compact_display:
            self._set_compact_row_heights()
            self._sync_split_row_heights()
            self._sync_fixed_vertical_position()
            return
        self._apply_wrap_row_heights()
        self._sync_fixed_vertical_position()

    def sample_font(self) -> QFont:
        return QFont(self._single_table.font())

    def set_display_mode(self, compact: bool) -> None:
        self._compact_display = compact
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            table.set_cell_display_mode(compact)
        self._apply_marks_to_tables()
        self._apply_row_layout()
        if not compact:
            QTimer.singleShot(0, self._apply_wrap_row_heights)
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            table.viewport().update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        QTimer.singleShot(0, self._sync_zoom_viewport)

    def _sync_zoom_viewport(self) -> None:
        vp = self._view.viewport().size()
        factor = max(0.01, self._zoom_percent / 100.0)
        w = max(320, int(vp.width() / factor))
        h = max(240, int(vp.height() / factor))
        if self._content.size() != QSize(w, h):
            self._content.resize(w, h)
        self._scene.setSceneRect(0, 0, w, h)

    def _apply_view_zoom(self) -> None:
        factor = max(0.01, self._zoom_percent / 100.0)
        self._view.resetTransform()
        self._view.scale(factor, factor)
        self._sync_zoom_viewport()

    def set_zoom_percent(self, percent: int, base_font: QFont | None = None) -> None:
        self._zoom_percent = percent
        if base_font is not None:
            self._base_font = QFont(base_font)
            for table in (self._single_table, self._fixed_table, self._scroll_table):
                table.apply_zoom_font(self._base_font)
        self._apply_view_zoom()
        self._apply_row_layout()

    def _set_compact_row_heights(self) -> None:
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            fm = QFontMetrics(table.font())
            h = max(24, fm.lineSpacing() + 6)
            vh = table.verticalHeader()
            if vh is not None:
                vh.setDefaultSectionSize(h)
            model = table.model()
            if model is None:
                continue
            for row in range(model.rowCount()):
                table.setRowHeight(row, h)
        self._sync_split_row_heights()

    def _apply_row_layout(self) -> None:
        if self._compact_display:
            self._set_compact_row_heights()
        else:
            self._apply_wrap_row_heights()
        self._sync_fixed_vertical_position()

    def _active_row_tables(self) -> list[NoCopyTableView]:
        if self._single_table.isVisible():
            return [self._single_table]
        out: list[NoCopyTableView] = []
        if self._fixed_table.isVisible():
            out.append(self._fixed_table)
        if self._scroll_table.isVisible():
            out.append(self._scroll_table)
        return out

    def _apply_wrap_row_heights(self) -> None:
        tables = self._active_row_tables()
        if not tables:
            return
        model = tables[0].model()
        if model is None or model.rowCount() <= 0:
            return
        for table in tables:
            table.setUpdatesEnabled(False)
        try:
            for row in range(model.rowCount()):
                max_h = 28
                for table in tables:
                    m = table.model()
                    if m is None:
                        continue
                    font = table.font()
                    for col in range(m.columnCount()):
                        idx = m.index(row, col)
                        if not idx.isValid():
                            continue
                        val = m.data(idx, Qt.ItemDataRole.DisplayRole)
                        col_w = table.columnWidth(col)
                        hh = table.horizontalHeader()
                        if hh is not None:
                            col_w = max(col_w, hh.sectionSize(col))
                        max_h = max(
                            max_h,
                            wrapped_text_height(
                                "" if val is None else str(val),
                                font,
                                max(col_w, 48),
                            ),
                        )
                for table in tables:
                    table.setRowHeight(row, max_h)
            self._sync_split_row_heights()
        finally:
            for table in tables:
                table.setUpdatesEnabled(True)

    def persist_layout(self) -> None:
        self._save_layout()

    def finalize_layout(self) -> None:
        self._layout_busy = True
        try:
            self._apply_column_widths()
        finally:
            self._layout_busy = False

    def hook_section_resized(self, callback) -> None:
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            hh = table.horizontalHeader()
            if hh is not None:
                hh.sectionResized.connect(callback)

    def apply_display_tuning(self, tuner) -> None:
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            tuner(table)

    def _visible_field_names(self) -> list[str]:
        return [f for f in self._field_names if f not in self._hidden_fields]

    def _fixed_count(self) -> int:
        visible = self._visible_field_names()
        if not self._fixed_through_field or not visible:
            return 0
        if self._fixed_through_field not in visible:
            return 0
        return visible.index(self._fixed_through_field) + 1

    def _visible_source_indices(self) -> list[int]:
        out: list[int] = []
        for i, name in enumerate(self._field_names):
            if name not in self._hidden_fields:
                out.append(i)
        return out

    def _rebuild_tables(self) -> None:
        if self._source is None:
            return
        visible_idx = self._visible_source_indices()
        k = self._fixed_count()
        split = 0 < k < len(visible_idx)

        self._single_table.hide()
        self._fixed_table.hide()
        self._scroll_table.hide()
        while self._root.count():
            item = self._root.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(self._content)

        if not visible_idx:
            self._root.addWidget(self._single_table, 1)
            self._single_model = VisibleSliceTableModel(self._source, [])
            self._single_table.setModel(self._single_model)
            self._single_table.show()
            self._wire_header_menu(self._single_table, 0)
            self._wire_body_menu(self._single_table)
            self._apply_copyable()
            self._apply_marks_to_tables()
            return

        if split:
            left = visible_idx[:k]
            right = visible_idx[k:]
            self._fixed_model = VisibleSliceTableModel(self._source, left)
            self._scroll_model = VisibleSliceTableModel(self._source, right)
            self._fixed_table.setModel(self._fixed_model)
            self._scroll_table.setModel(self._scroll_model)
            self._fixed_table.show()
            self._scroll_table.show()
            self._root.addWidget(self._fixed_table, 0)
            self._root.addWidget(self._scroll_table, 1)
            self._configure_split_panes()
            self._wire_header_menu(self._fixed_table, 0)
            self._wire_header_menu(self._scroll_table, k)
            self._wire_body_menu(self._fixed_table)
            self._wire_body_menu(self._scroll_table)
            self._sync_scroll_bars()
        else:
            from .table_delegate import WrapTextTableDelegate

            highlight = FIXED_COLUMN_COLOR if k >= len(visible_idx) and k > 0 else None
            self._single_table.setItemDelegate(
                WrapTextTableDelegate(
                    self._single_table,
                    cell_highlight=highlight,
                    compact=self._compact_display,
                )
            )
            self._single_model = VisibleSliceTableModel(self._source, visible_idx)
            self._single_table.setModel(self._single_model)
            self._single_table.show()
            self._root.addWidget(self._single_table, 1)
            self._configure_single_pane(self._single_table)
            self._wire_header_menu(self._single_table, 0)
            self._wire_body_menu(self._single_table)

        self._apply_copyable()
        self._apply_marks_to_tables()
        self._apply_column_widths()
        self._update_filter_header_indicators()
        self._refresh_header_selection_paint()
        if self._fixed_table.isVisible() and self._scroll_table.isVisible():
            self._configure_split_panes()
            self._sync_split_row_heights()
            self._sync_scroll_bars()
        elif self._single_table.isVisible():
            self._configure_single_pane(self._single_table)
        if self._base_font is not None:
            for table in (self._single_table, self._fixed_table, self._scroll_table):
                table.apply_zoom_font(self._base_font)
        self._apply_view_zoom()
        self._apply_row_layout()

    def _update_filter_header_indicators(self) -> None:
        show = self._values_fetcher is not None
        k = self._fixed_count()
        tables: list[tuple[NoCopyTableView, int]] = []
        if self._single_table.isVisible():
            tables.append((self._single_table, 0))
        if self._fixed_table.isVisible():
            tables.append((self._fixed_table, 0))
        if self._scroll_table.isVisible():
            tables.append((self._scroll_table, k))
        for table, _offset in tables:
            hh = table.horizontalHeader()
            if not isinstance(hh, FilterableHeaderView):
                continue
            hh.set_filter_buttons_visible(show)
            model = table.model()
            active: set[int] = set()
            if isinstance(model, VisibleSliceTableModel):
                for proxy in range(model.columnCount()):
                    src = model.source_column_index(proxy)
                    if 0 <= src < len(self._field_names):
                        fname = self._field_names[src]
                        if self._header_filters.get(fname):
                            active.add(proxy)
            hh.set_active_filter_sections(active)

    def _configure_table_chrome(self, table: NoCopyTableView) -> None:
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setLineWidth(0)
        table.setStyleSheet(_TABLE_CHROME_STYLE)
        table.setCornerButtonEnabled(False)
        table.setShowGrid(True)

    def _configure_single_pane(self, table: NoCopyTableView) -> None:
        self._configure_table_chrome(table)
        table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        table.setMinimumWidth(0)
        table.setMaximumWidth(16777215)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        vh = table.verticalHeader()
        if vh is not None:
            vh.show()
        hh = table.horizontalHeader()
        if hh is not None:
            hh.setStyleSheet("")

    def _configure_split_panes(self) -> None:
        fixed = self._fixed_table
        scroll = self._scroll_table
        for table in (fixed, scroll):
            self._configure_table_chrome(table)
        fixed.setStyleSheet(_FROZEN_EDGE_STYLE)
        scroll.setStyleSheet(_TABLE_CHROME_STYLE)
        fixed.setViewportMargins(0, 0, 0, 0)
        fixed.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        fixed.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        fixed_vsb = fixed.verticalScrollBar()
        if fixed_vsb is not None:
            fixed_vsb.setVisible(False)
        fixed.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        fixed.setMinimumWidth(0)
        scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        scroll.setViewportMargins(0, 0, 0, 0)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        fixed_vh = fixed.verticalHeader()
        scroll_vh = scroll.verticalHeader()
        if fixed_vh is not None:
            fixed_vh.show()
        if scroll_vh is not None:
            scroll_vh.hide()
            scroll_vh.setFixedWidth(0)
            scroll_vh.setMaximumWidth(0)
        for hh in (fixed.horizontalHeader(), scroll.horizontalHeader()):
            if hh is not None:
                hh.setStyleSheet("")
        old_wheel = getattr(fixed, "_wheel_forward_filter", None)
        for widget in getattr(fixed, "_wheel_forward_widgets", ()):
            if old_wheel is not None:
                widget.removeEventFilter(old_wheel)
        wheel_targets: list[QObject] = []
        vp = fixed.viewport()
        if vp is not None:
            wheel_targets.append(vp)
        if fixed_vh is not None:
            wheel_targets.append(fixed_vh)
        if wheel_targets:
            wheel_filt = _SplitPaneWheelFilter(self, scroll)
            for widget in wheel_targets:
                widget.installEventFilter(wheel_filt)
            fixed._wheel_forward_filter = wheel_filt
            fixed._wheel_forward_widgets = tuple(wheel_targets)
        scroll_vp = scroll.viewport()
        old_vp_sync = getattr(scroll, "_viewport_sync_filter", None)
        if old_vp_sync is not None and scroll_vp is not None:
            scroll_vp.removeEventFilter(old_vp_sync)
        if scroll_vp is not None:
            vp_sync = _SplitViewportSyncFilter(self)
            scroll_vp.installEventFilter(vp_sync)
            scroll._viewport_sync_filter = vp_sync
        fixed_hh = fixed.horizontalHeader()
        if isinstance(fixed_hh, FilterableHeaderView) and fixed_hh.count() > 0:
            fixed_hh.set_last_section_index(fixed_hh.count() - 1)
        self._update_fixed_pane_width()

    def _fixed_pane_target_width(self) -> int:
        hh = self._fixed_table.horizontalHeader()
        if hh is None or hh.count() <= 0:
            return 48
        last = hh.count() - 1
        width = hh.sectionViewportPosition(last) + hh.sectionSize(last)
        vh = self._fixed_table.verticalHeader()
        if vh is not None and vh.isVisible():
            width += vh.width()
        return max(width, 48)

    def _update_fixed_pane_width(self) -> None:
        if not self._fixed_table.isVisible():
            return
        self._fixed_table.setFixedWidth(self._fixed_pane_target_width())

    def _sync_split_row_heights(self) -> None:
        if not (self._fixed_table.isVisible() and self._scroll_table.isVisible()):
            return
        model = self._fixed_table.model()
        if model is None:
            return
        for row in range(model.rowCount()):
            h = max(self._fixed_table.rowHeight(row), self._scroll_table.rowHeight(row))
            self._fixed_table.setRowHeight(row, h)
            self._scroll_table.setRowHeight(row, h)

    def _wire_header_menu(self, table: NoCopyTableView, visible_offset: int) -> None:
        hh = table.horizontalHeader()
        if hh is None:
            return
        old = getattr(table, "_header_menu_filter", None)
        if old is not None:
            hh.removeEventFilter(old)
            vp_old = hh.viewport()
            if vp_old is not None:
                vp_old.removeEventFilter(old)
        filt = _HeaderMenuFilter(self, table, visible_offset=visible_offset)
        hh.installEventFilter(filt)
        vp = hh.viewport()
        if vp is not None:
            vp.installEventFilter(filt)
        table._header_menu_filter = filt  # keep reference

    def _wire_body_menu(self, table: NoCopyTableView) -> None:
        old = getattr(table, "_body_mark_filter", None)
        if old is not None:
            table.viewport().removeEventFilter(old)
            vh = table.verticalHeader()
            if vh is not None:
                vh.removeEventFilter(old)
        filt = _BodyMarkFilter(self, table)
        table._body_mark_filter = filt

    def _row_key_for_index(self, row: int) -> str | None:
        if self._source is None or row < 0 or row >= self._source.rowCount():
            return None
        return row_key_from_dict(
            self._source.row_data(row),
            pk_columns=self._pk_columns,
            all_columns=self._field_names,
        )

    def _persist_cells_from_indices(self, cells: set[tuple[int, int]]) -> set[tuple[str, str]]:
        out: set[tuple[str, str]] = set()
        for row, src_col in cells:
            row_key = self._row_key_for_index(row)
            if not row_key:
                continue
            if 0 <= src_col < len(self._field_names):
                out.add((row_key, self._field_names[src_col]))
        return out

    def _persist_rows_from_indices(self, rows: set[int]) -> set[str]:
        out: set[str] = set()
        for row in rows:
            row_key = self._row_key_for_index(row)
            if row_key:
                out.add(row_key)
        return out

    def _mark_lookup(self, row: int, src_col: int) -> str | None:
        return mark_color_for_cell(
            row,
            src_col,
            row_marks=self._row_marks,
            cell_marks=self._cell_marks,
        )

    def _apply_marks_to_tables(self) -> None:
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            table.set_mark_lookup(self._mark_lookup)

    def _refresh_mark_display(self) -> None:
        self._apply_marks_to_tables()
        for table in (self._single_table, self._fixed_table, self._scroll_table):
            table.refresh_cell_display()

    def _source_cells_from_table(self, table: NoCopyTableView) -> set[tuple[int, int]]:
        model = table.model()
        if not isinstance(model, VisibleSliceTableModel):
            return set()
        sm = table.selectionModel()
        indexes = list(sm.selectedIndexes()) if sm is not None else []
        if not indexes:
            cur = table.currentIndex()
            if cur.isValid():
                indexes = [cur]
        out: set[tuple[int, int]] = set()
        for idx in indexes:
            out.add((idx.row(), model.source_column_index(idx.column())))
        return out

    def _rows_from_table(self, table: NoCopyTableView, clicked_row: int) -> set[int]:
        sm = table.selectionModel()
        rows = {idx.row() for idx in (sm.selectedIndexes() if sm is not None else [])}
        if clicked_row >= 0 and clicked_row not in rows:
            table.selectRow(clicked_row)
            rows = {clicked_row}
        elif not rows and clicked_row >= 0:
            rows = {clicked_row}
        return rows

    def _show_cell_mark_menu(self, table: NoCopyTableView, global_pos) -> None:
        cells = self._source_cells_from_table(table)
        if not cells:
            return
        menu = QMenu(self)

        persist_cells = self._persist_cells_from_indices(cells)

        def on_color(color: str) -> None:
            apply_cell_mark_persisted(
                persist_cells,
                color,
                cell_marks=self._persist_cell_marks,
            )
            self.sync_runtime_marks()
            self.schedule_save_marks()

        def on_clear() -> None:
            clear_cell_marks_persisted(persist_cells, cell_marks=self._persist_cell_marks)
            self.sync_runtime_marks()
            self.schedule_save_marks()

        add_mark_menu(menu, on_color=on_color, on_clear=on_clear)
        menu.exec(global_pos)

    def _show_row_mark_menu(self, table: NoCopyTableView, clicked_row: int, global_pos) -> None:
        rows = self._rows_from_table(table, clicked_row)
        if not rows:
            return
        menu = QMenu(self)

        persist_rows = self._persist_rows_from_indices(rows)

        def on_color(color: str) -> None:
            apply_row_mark_persisted(
                persist_rows,
                color,
                row_marks=self._persist_row_marks,
                cell_marks=self._persist_cell_marks,
            )
            self.sync_runtime_marks()
            self.schedule_save_marks()

        def on_clear() -> None:
            clear_row_marks_persisted(
                persist_rows,
                row_marks=self._persist_row_marks,
                cell_marks=self._persist_cell_marks,
            )
            self.sync_runtime_marks()
            self.schedule_save_marks()

        add_mark_menu(menu, on_color=on_color, on_clear=on_clear)
        menu.exec(global_pos)

    def _top_visible_row(self, table: NoCopyTableView) -> int:
        row = table.rowAt(0)
        if row >= 0:
            return row
        model = table.model()
        sb = table.verticalScrollBar()
        if model is None or sb is None or model.rowCount() <= 0:
            return 0
        offset = sb.value()
        y = 0
        for r in range(model.rowCount()):
            h = table.rowHeight(r)
            if y + h > offset:
                return r
            y += h
        return max(0, model.rowCount() - 1)

    def _sync_fixed_vertical_position(self) -> None:
        if self._scroll_sync_busy or self._layout_busy:
            return
        if not (self._fixed_table.isVisible() and self._scroll_table.isVisible()):
            return
        model = self._fixed_model
        if model is None or model.rowCount() <= 0:
            return
        top = self._top_visible_row(self._scroll_table)
        top = min(top, model.rowCount() - 1)
        self._scroll_sync_busy = True
        try:
            self._fixed_table.scrollTo(
                model.index(top, 0),
                QAbstractItemView.ScrollHint.PositionAtTop,
            )
        finally:
            self._scroll_sync_busy = False

    def _sync_scroll_bars(self) -> None:
        if not (self._fixed_table.isVisible() and self._scroll_table.isVisible()):
            return
        if self._scroll_disconnect is not None:
            self._scroll_disconnect()
            self._scroll_disconnect = None
        sv = self._scroll_table.verticalScrollBar()
        if sv is None:
            return

        def on_scroll_changed(*_args) -> None:
            self._sync_fixed_vertical_position()

        sv.valueChanged.connect(on_scroll_changed)
        sv.sliderMoved.connect(on_scroll_changed)
        sv.rangeChanged.connect(on_scroll_changed)

        def disconnect() -> None:
            sv.valueChanged.disconnect(on_scroll_changed)
            sv.sliderMoved.disconnect(on_scroll_changed)
            sv.rangeChanged.disconnect(on_scroll_changed)

        self._scroll_disconnect = disconnect
        self._sync_fixed_vertical_position()

    def _set_header_selection(self, start: int, end: int) -> None:
        self._header_sel_start = start
        self._header_sel_end = end
        self._refresh_header_selection_paint()

    def _extend_header_selection(self, end: int) -> None:
        if self._header_sel_start is None:
            self._header_sel_start = end
        self._header_sel_end = end
        self._refresh_header_selection_paint()

    def _refresh_header_selection_paint(self) -> None:
        sel = self._selection_visible_range()
        lo, hi = (-1, -1) if sel is None else sel
        k = self._fixed_count()
        tables: list[tuple[NoCopyTableView, int]] = []
        if self._single_table.isVisible():
            tables.append((self._single_table, 0))
        if self._fixed_table.isVisible():
            tables.append((self._fixed_table, 0))
        if self._scroll_table.isVisible():
            tables.append((self._scroll_table, k))
        for table, offset in tables:
            hh = table.horizontalHeader()
            if not isinstance(hh, FilterableHeaderView):
                continue
            model = table.model()
            selected: set[int] = set()
            if isinstance(model, VisibleSliceTableModel):
                for proxy in range(model.columnCount()):
                    vis = offset + proxy
                    if lo <= vis <= hi:
                        selected.add(proxy)
            hh.set_selected_sections(selected)

    def _selection_visible_range(self) -> tuple[int, int] | None:
        if self._header_sel_start is None or self._header_sel_end is None:
            return None
        return min(self._header_sel_start, self._header_sel_end), max(
            self._header_sel_start, self._header_sel_end
        )

    def _show_header_menu(self, global_pos, clicked_visible: int) -> None:
        menu = QMenu(self)
        act_fix = menu.addAction("固定至此列")
        act_unfix = menu.addAction("取消固定列")
        act_unfix.setEnabled(bool(self._fixed_through_field))
        menu.addSeparator()
        act_hide = menu.addAction("隐藏")
        act_show_all = menu.addAction("取消所有隐藏列")
        act_show_all.setEnabled(bool(self._hidden_fields))

        chosen = menu.exec(global_pos)
        if chosen is act_fix:
            visible = self._visible_field_names()
            if 0 <= clicked_visible < len(visible):
                self._fixed_through_field = visible[clicked_visible]
                self._rebuild_tables()
                self.schedule_save_layout()
                self.layout_changed.emit()
        elif chosen is act_unfix:
            self._fixed_through_field = None
            self._rebuild_tables()
            self.schedule_save_layout()
            self.layout_changed.emit()
        elif chosen is act_hide:
            sel = self._selection_visible_range()
            if sel is None:
                lo = hi = clicked_visible
            else:
                lo, hi = sel
            visible = self._visible_field_names()
            for i in range(lo, hi + 1):
                if 0 <= i < len(visible):
                    self._hidden_fields.add(visible[i])
            if self._fixed_through_field in self._hidden_fields:
                self._fixed_through_field = None
            self._rebuild_tables()
            self.schedule_save_layout()
            self.layout_changed.emit()
        elif chosen is act_show_all:
            self._hidden_fields.clear()
            self._rebuild_tables()
            self.schedule_save_layout()
            self.layout_changed.emit()

    def _open_filter_dialog(
        self, clicked_visible: int, *, anchor_global=None
    ) -> None:
        visible = self._visible_field_names()
        if clicked_visible < 0 or clicked_visible >= len(visible):
            return
        field = visible[clicked_visible]
        label = self._header_labels.get(field, field)
        if not self._values_fetcher:
            return

        def fetch(q: str | None) -> dict[str, Any]:
            assert self._values_fetcher is not None
            return dict(self._values_fetcher(field, q))

        dlg = ColumnFilterDialog(
            self,
            column_label=label,
            fetch_values=fetch,
            selected=self._header_filters.get(field),
            sort_direction=(
                self._sort_direction if self._sort_column == field else None
            ),
            anchor_global=anchor_global,
        )
        dlg.sort_requested.connect(
            lambda direction, f=field: self._apply_column_sort(f, direction)
        )
        if dlg.exec() != ColumnFilterDialog.DialogCode.Accepted:
            return
        vals = dlg.selected_values()
        if vals:
            self._header_filters[field] = vals
        elif field in self._header_filters:
            del self._header_filters[field]
        self._update_filter_header_indicators()
        self.filters_changed.emit()

    def _apply_column_sort(self, field: str, direction: str) -> None:
        self._sort_column = field
        self._sort_direction = direction if direction in ("asc", "desc") else "asc"
        self.sort_changed.emit()

    def _on_section_resized(self, logical: int, _old: int, new: int) -> None:
        sender = self.sender()
        table = None
        if self._single_table.isVisible():
            table = self._single_table
        elif sender is self._fixed_table.horizontalHeader():
            table = self._fixed_table
        elif sender is self._scroll_table.horizontalHeader():
            table = self._scroll_table
        if table is None:
            return
        model = table.model()
        if not isinstance(model, VisibleSliceTableModel) or not self._source:
            return
        src_col = model.source_column_index(logical)
        if 0 <= src_col < len(self._field_names):
            self._column_widths[self._field_names[src_col]] = new
            self.schedule_save_layout()
        if table is self._fixed_table:
            self._update_fixed_pane_width()
        if not self._compact_display:
            self._apply_wrap_row_heights()

    def _apply_column_widths(self) -> None:
        defaults = [88, 128, 168, 128, 96, 72, 160, 140, 200, 120, 100]

        def apply_to(table: NoCopyTableView) -> None:
            model = table.model()
            hh = table.horizontalHeader()
            if not isinstance(model, VisibleSliceTableModel) or hh is None:
                return
            for proxy in range(model.columnCount()):
                src = model.source_column_index(proxy)
                name = self._field_names[src] if 0 <= src < len(self._field_names) else ""
                w = self._column_widths.get(name)
                if w is None:
                    w = defaults[proxy % len(defaults)]
                hh.resizeSection(proxy, int(w))

        apply_to(self._single_table)
        apply_to(self._fixed_table)
        apply_to(self._scroll_table)
        self._update_fixed_pane_width()

    def _apply_copyable(self) -> None:
        def map_fields(table: NoCopyTableView, offset: int = 0) -> None:
            model = table.model()
            if not isinstance(model, VisibleSliceTableModel):
                table.set_copyable_columns(set())
                return
            idxs: set[int] = set()
            for proxy in range(model.columnCount()):
                src = model.source_column_index(proxy)
                if 0 <= src < len(self._field_names):
                    if self._field_names[src] in self._copyable_fields:
                        idxs.add(proxy)
            table.set_copyable_columns(idxs)

        map_fields(self._single_table)
        map_fields(self._fixed_table)
        map_fields(self._scroll_table)
