"""表格单元格：折叠单行省略 / 全显示换行两种模式。"""
from __future__ import annotations

from collections.abc import Callable, Iterable

from PySide6.QtCore import QEvent, QRect, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QHelpEvent,
    QPainter,
    QTextDocument,
)
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableView, QToolTip

AUTO_COLUMN_MAX_WIDTH = 480

_WRAP_FLAGS = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
_COMPACT_FLAGS = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


def wrapped_text_height(
    text: str,
    font: QFont,
    column_width: int,
    *,
    h_pad: int = 8,
    v_pad: int = 6,
    min_h: int = 28,
) -> int:
    s = "" if text is None else str(text).strip()
    if not s:
        return min_h
    inner_w = max(40, column_width - h_pad)
    fm = QFontMetrics(font)
    if fm.horizontalAdvance(s) <= inner_w:
        return max(min_h, fm.height() + v_pad)
    doc = QTextDocument()
    doc.setDefaultFont(font)
    doc.setPlainText(s)
    doc.setTextWidth(inner_w)
    return max(min_h, int(doc.size().height()) + v_pad)


def cell_single_line_width(
    text: str,
    font: QFont,
    *,
    pad: int = 8,
    max_w: int = AUTO_COLUMN_MAX_WIDTH,
    min_w: int = 40,
) -> int:
    s = "" if text is None else str(text).strip()
    if not s:
        return min_w
    fm = QFontMetrics(font)
    w = 0
    for line in s.splitlines() or [s]:
        line = line.strip()
        if line:
            w = max(w, fm.horizontalAdvance(line))
    return max(min_w, min(w + pad, max_w))


def column_auto_width(
    *,
    header_text: str,
    cell_texts: Iterable[str],
    font: QFont,
    header_font: QFont | None = None,
    pad: int = 16,
    min_w: int = 48,
    max_w: int = AUTO_COLUMN_MAX_WIDTH,
) -> int:
    hf = header_font or font
    hfm = QFontMetrics(hf)
    w = hfm.horizontalAdvance(str(header_text or "")) + pad
    for text in cell_texts:
        w = max(w, cell_single_line_width(text, font, pad=pad, max_w=max_w, min_w=min_w))
    return max(min_w, min(w, max_w))


class WrapTextTableDelegate(QStyledItemDelegate):
    """compact=True：单行省略 + 悬停 tooltip；compact=False：换行 + 行高自适应。"""

    _H_PAD = 8
    _V_PAD = 6
    _MIN_ROW = 28

    def __init__(
        self,
        parent=None,
        *,
        cell_highlight: str | None = None,
        compact: bool = True,
        mark_lookup: Callable[[int, int], str | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._cell_highlight = cell_highlight
        self._compact = compact
        self._mark_lookup = mark_lookup

    def set_compact(self, compact: bool) -> None:
        self._compact = compact

    def set_mark_lookup(self, lookup: Callable[[int, int], str | None] | None) -> None:
        self._mark_lookup = lookup

    def paint(self, painter, option: QStyleOptionViewItem, index) -> None:
        if not index.isValid():
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)

        text = index.data(Qt.ItemDataRole.DisplayRole)
        text = "" if text is None else str(text)

        style = opt.widget.style() if opt.widget else None
        mark_hex = None
        if self._mark_lookup is not None:
            mark_hex = self._mark_lookup(index.row(), self._source_column(index))
        if mark_hex:
            painter.save()
            painter.fillRect(opt.rect, QBrush(QColor(mark_hex)))
            painter.restore()
        elif self._cell_highlight:
            painter.save()
            painter.fillRect(opt.rect, QBrush(QColor(self._cell_highlight)))
            painter.restore()
        elif style is not None:
            style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, opt, painter, opt.widget)

        if not text:
            return

        font = opt.font
        if opt.widget:
            font = opt.widget.font()
        inner = opt.rect.adjusted(self._H_PAD // 2, self._V_PAD // 2, -self._H_PAD // 2, -self._V_PAD // 2)

        painter.save()
        painter.setFont(font)
        painter.setPen(opt.palette.color(opt.palette.currentColorGroup(), opt.palette.ColorRole.Text))
        if self._compact:
            fm = QFontMetrics(font)
            shown = fm.elidedText(text, Qt.TextElideMode.ElideRight, max(inner.width(), 1))
            painter.drawText(inner, int(_COMPACT_FLAGS), shown)
        else:
            painter.drawText(inner, int(_WRAP_FLAGS), text)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        text = index.data(Qt.ItemDataRole.DisplayRole)
        text = "" if text is None else str(text)
        col_w = self._cell_width(option, index)
        if self._compact or not text.strip():
            return QSize(col_w, self._MIN_ROW)

        font = option.font
        if option.widget:
            font = option.widget.font()
        h = wrapped_text_height(
            text,
            font,
            col_w,
            h_pad=self._H_PAD,
            v_pad=self._V_PAD,
            min_h=self._MIN_ROW,
        )
        return QSize(col_w, h)

    def helpEvent(
        self,
        event: QHelpEvent,
        view,
        option: QStyleOptionViewItem,
        index,
    ) -> bool:
        if not self._compact or not index.isValid():
            return super().helpEvent(event, view, option, index)
        if isinstance(event, QHelpEvent) and event.type() == QEvent.Type.ToolTip:
            text = index.data(Qt.ItemDataRole.DisplayRole)
            if text is not None and str(text).strip():
                QToolTip.showText(event.globalPos(), str(text), view)
                return True
        return super().helpEvent(event, view, option, index)

    def _source_column(self, index) -> int:
        from .table_model import VisibleSliceTableModel

        model = index.model()
        if isinstance(model, VisibleSliceTableModel):
            return model.source_column_index(index.column())
        return index.column()

    def _cell_width(self, option: QStyleOptionViewItem, index) -> int:
        w = option.rect.width()
        if w > 0:
            return w
        widget = option.widget
        if isinstance(widget, QTableView):
            return widget.columnWidth(index.column())
        return 128
