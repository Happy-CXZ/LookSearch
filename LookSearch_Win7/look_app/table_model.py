from __future__ import annotations

from typing import Any, Sequence

from PySide2.QtCore import QAbstractTableModel, QModelIndex, Qt


class VisibleSliceTableModel(QAbstractTableModel):
    """将 DictTableModel 的若干源列映射为连续代理列（用于固定区/滚动区）。"""

    def __init__(
        self,
        source: "DictTableModel",
        source_column_indices: list[int],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._source = source
        self._indices = list(source_column_indices)
        source.modelAboutToBeReset.connect(self._before_source_reset)
        source.modelReset.connect(self._after_source_reset)

    def set_source_columns(self, source_column_indices: list[int]) -> None:
        self.beginResetModel()
        self._indices = list(source_column_indices)
        self.endResetModel()

    def source_column_index(self, proxy_column: int) -> int:
        return self._indices[proxy_column]

    def proxy_column_for_source(self, source_column: int) -> int | None:
        try:
            return self._indices.index(source_column)
        except ValueError:
            return None

    def _before_source_reset(self) -> None:
        self.beginResetModel()

    def _after_source_reset(self) -> None:
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        if parent and parent.isValid():
            return 0
        return self._source.rowCount()

    def columnCount(self, parent: QModelIndex | None = None) -> int:
        if parent and parent.isValid():
            return 0
        return len(self._indices)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        src_col = self._indices[index.column()]
        return self._source.data(
            self._source.index(index.row(), src_col),
            role,
        )

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if orientation != Qt.Orientation.Horizontal or section < 0 or section >= len(self._indices):
            return None
        return self._source.headerData(self._indices[section], orientation, role)


class DictTableModel(QAbstractTableModel):
    """字典行表格模型。

    _columns：API 返回 JSON 的键（英文列名），用于 row.get(key) 取单元格。
    _header_labels：表头显示文案（优先 COLUMN_COMMENT，无则与 _columns 相同）。
    """

    def __init__(
        self,
        columns: Sequence[str],
        rows: list[dict[str, Any]],
        *,
        header_labels: Sequence[str] | None = None,
    ) -> None:
        super().__init__()
        self._columns = list(columns)
        self._header_labels = list(header_labels) if header_labels is not None else list(columns)

        self._rows = rows

    def set_data(
        self,
        columns: Sequence[str],
        rows: list[dict[str, Any]],
        *,
        header_labels: Sequence[str] | None = None,
    ) -> None:
        self.beginResetModel()
        self._columns = list(columns)
        self._header_labels = list(header_labels) if header_labels is not None else list(columns)
        self._rows = rows
        self.endResetModel()

    def row_data(self, row: int) -> dict[str, Any]:
        return self._rows[row]

    def column_field(self, column: int) -> str:
        return self._columns[column]

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        if parent and parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex | None = None) -> int:
        if parent and parent.isValid():
            return 0
        return len(self._columns)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            row = self._rows[index.row()]
            key = self._columns[index.column()]  # 数据键始终是英文字段名
            v = row.get(key)
            if v is None:
                return ""
            return str(v)
        if role == Qt.ItemDataRole.ToolTipRole:
            row = self._rows[index.row()]
            key = self._columns[index.column()]
            v = row.get(key)
            if v is None:
                return None
            s = str(v).strip()
            return s if s else None
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self._header_labels):
            return self._header_labels[section]
        return str(section + 1)
