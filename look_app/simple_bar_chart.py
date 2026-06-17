"""不依赖 QtCharts 的简易静态柱状图（QPainter）。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


class SimpleStaticBarChart(QWidget):
    def __init__(self, labels: list[str], values: list[float], parent=None) -> None:
        super().__init__(parent)
        self._labels = labels
        self._values = values
        self.setMinimumHeight(300)
        self.setMinimumWidth(400)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        margin_l, margin_r, margin_t, margin_b = 48, 24, 36, 56
        chart_w = w - margin_l - margin_r
        chart_h = h - margin_t - margin_b
        if not self._values or chart_w <= 0 or chart_h <= 0:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "无数据")
            return

        vmax = max(self._values) or 1.0
        n = len(self._values)
        gap = 8
        bar_w = max(12.0, (chart_w - gap * (n + 1)) / n)

        painter.fillRect(self.rect(), QColor(255, 255, 255))
        painter.setPen(QPen(QColor(220, 230, 240)))
        for i in range(5):
            y = margin_t + chart_h * i / 4
            painter.drawLine(QPointF(margin_l, y), QPointF(margin_l + chart_w, y))

        colors = [
            QColor(43, 108, 176),
            QColor(56, 161, 105),
            QColor(214, 158, 46),
            QColor(128, 90, 213),
            QColor(229, 62, 62),
        ]
        x = margin_l + gap
        for i, val in enumerate(self._values):
            bh = chart_h * (val / vmax)
            rect = QRectF(x, margin_t + chart_h - bh, bar_w, bh)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colors[i % len(colors)])
            painter.drawRoundedRect(rect, 4, 4)
            painter.setPen(QColor(45, 55, 72))
            font = QFont()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(
                QRectF(x - 6, margin_t + chart_h + 4, bar_w + 12, margin_b - 8),
                Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                self._labels[i][:6] + ("…" if len(self._labels[i]) > 6 else ""),
            )
            x += bar_w + gap

        painter.setPen(QColor(45, 55, 72))
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(QRectF(0, 8, w, 24), Qt.AlignmentFlag.AlignHCenter, "业务指标示意（静态）")
