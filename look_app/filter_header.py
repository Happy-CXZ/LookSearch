"""表头筛选按钮：固定区/滚动区列标题右侧 ▼，点击打开筛选弹窗。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHeaderView


class FilterableHeaderView(QHeaderView):
    FILTER_BTN_W = 18
    FILTER_CLICK_SIZE = 16
    RESIZE_GRIP_W = 8

    def __init__(self, orientation: Qt.Orientation, parent=None) -> None:
        super().__init__(orientation, parent)
        self._active_filters: set[int] = set()
        self._selected_sections: set[int] = set()
        self._show_filter_btn = False
        self._last_section_index = -1

    def set_last_section_index(self, logical_index: int) -> None:
        self._last_section_index = logical_index
        self.viewport().update()

    def set_filter_buttons_visible(self, visible: bool) -> None:
        if self._show_filter_btn != visible:
            self._show_filter_btn = visible
            self.viewport().update()

    def set_active_filter_sections(self, logical_indices: set[int]) -> None:
        self._active_filters = set(logical_indices)
        self.viewport().update()

    def set_selected_sections(self, logical_indices: set[int]) -> None:
        prev = self._selected_sections
        self._selected_sections = set(logical_indices)
        for idx in prev | self._selected_sections:
            if idx >= 0:
                self.updateSection(idx)
        self.viewport().update()

    def _viewport_pos(self, pos) -> QPoint:
        if isinstance(pos, QPoint):
            p = QPoint(pos)
        else:
            p = QPoint(int(pos.x()), int(pos.y()))
        return self.viewport().mapFrom(self, p)

    def section_content_rect(self, logical_index: int) -> QRect:
        x = self.sectionViewportPosition(logical_index)
        w = self.sectionSize(logical_index)
        return QRect(x, 0, w, self.viewport().height())

    def _filter_inset(self, logical_index: int) -> int:
        if logical_index >= 0 and logical_index == self._last_section_index:
            return 4
        return 0

    def filter_button_rect(self, logical_index: int) -> QRect:
        """绘制 ▼ 的区域（避开列右缘拖拽手柄）。"""
        rect = self.section_content_rect(logical_index)
        inset = self._filter_inset(logical_index)
        right = rect.right() - self.RESIZE_GRIP_W - inset
        return QRect(
            right - self.FILTER_BTN_W + 1,
            rect.top(),
            self.FILTER_BTN_W,
            rect.height(),
        )

    def filter_click_rect(self, logical_index: int) -> QRect:
        """可点击区域：仅 ▼ 字符附近，避免误触列宽拖拽区。"""
        paint = self.filter_button_rect(logical_index)
        if paint.isEmpty():
            return paint
        side = min(self.FILTER_CLICK_SIZE, paint.width(), paint.height())
        cx = paint.center().x()
        cy = paint.center().y()
        return QRect(cx - side // 2, cy - side // 2, side, side)

    def resize_handle_logical_index(self, pos) -> int:
        """双击列间分隔线时返回左侧列 logical index，否则 -1。"""
        if not self._show_filter_btn:
            return self._resize_handle_logical_index_plain(pos)
        x = int(pos.x()) if hasattr(pos, "x") else int(pos)
        grip = max(4, self.RESIZE_GRIP_W // 2 + 2)
        for logical in range(self.count()):
            edge = self.sectionViewportPosition(logical) + self.sectionSize(logical)
            if abs(x - edge) <= grip:
                return logical
        return -1

    def _resize_handle_logical_index_plain(self, pos) -> int:
        x = int(pos.x()) if hasattr(pos, "x") else int(pos)
        grip = 4
        for logical in range(self.count()):
            edge = self.sectionViewportPosition(logical) + self.sectionSize(logical)
            if abs(x - edge) <= grip:
                return logical
        return -1

    def popup_anchor_global(self, logical_index: int) -> QPoint:
        """筛选弹窗锚点：▼ 按钮下方，左对齐列区域。"""
        section = self.section_content_rect(logical_index)
        btn = self.filter_button_rect(logical_index)
        x = section.left()
        y = max(section.bottom(), btn.bottom()) + 2
        return self.viewport().mapToGlobal(QPoint(x, y))

    def is_filter_button_hit(self, logical_index: int, pos) -> bool:
        if not self._show_filter_btn or logical_index < 0:
            return False
        return self.filter_click_rect(logical_index).contains(pos)

    def is_on_resize_handle(self, pos) -> bool:
        return self.resize_handle_logical_index(pos) >= 0

    def logical_index_at_pos(self, pos) -> int:
        return self.logicalIndexAt(pos)

    def paintSection(self, painter: QPainter, rect: QRect, logical_index: int) -> None:
        super().paintSection(painter, rect, logical_index)
        if logical_index in self._selected_sections:
            painter.save()
            fill = QColor("#93c5fd")
            fill.setAlpha(90)
            painter.fillRect(rect, fill)
            painter.setPen(QPen(QColor("#2563eb"), 2))
            painter.drawLine(rect.left(), rect.bottom() - 1, rect.right(), rect.bottom() - 1)
            painter.restore()
        if not self._show_filter_btn or logical_index < 0:
            return
        btn = self.filter_button_rect(logical_index)
        active = logical_index in self._active_filters
        painter.save()
        painter.setPen(QColor("#1d4ed8" if active else "#64748b"))
        painter.drawText(btn, Qt.AlignmentFlag.AlignCenter, "▼")
        painter.restore()
