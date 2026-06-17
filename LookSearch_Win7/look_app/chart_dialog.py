"""
图表示意对话框。

显式依赖 PySide2.QtCharts（Qt Charts 绑定模块）。若当前 Python 环境未包含该子模块，
则回退到 simple_bar_chart（QPainter），无需单独安装。
"""
from __future__ import annotations

from PySide2.QtCore import Qt
from PySide2.QtGui import QPainter
from PySide2.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

from .simple_bar_chart import SimpleStaticBarChart

try:
    import PySide2.QtCharts  # noqa: F401
    from PySide2.QtCharts import (
        QBarCategoryAxis,
        QBarSeries,
        QBarSet,
        QChart,
        QChartView,
        QValueAxis,
    )

    _CHARTS_AVAILABLE = True
except ImportError:
    _CHARTS_AVAILABLE = False
    QChartView = None  # type: ignore[misc, assignment]


class ChartDialog(QDialog):
    """演示用静态柱状图；有 QtCharts 用 QChartView，否则用 QPainter。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("图表示意（Demo）")
        lay = QVBoxLayout(self)
        lay.addWidget(
            QLabel("以下为界面演示用静态数据，正式环境可替换为真实统计口径与接口。")
        )
        labels = ["门诊人次", "药品收入", "检验项", "住院床日", "随访"]
        values = [128.0, 96.0, 72.0, 54.0, 38.0]

        if _CHARTS_AVAILABLE and QChartView is not None:
            cv = QChartView()
            cv.setRenderHint(QPainter.Antialiasing)
            chart = QChart()
            chart.setTitle("业务指标示意（静态）")
            series = QBarSeries()
            bar_set = QBarSet("数值")
            for v in values:
                bar_set.append(v)
            series.append(bar_set)
            chart.addSeries(series)
            axis_x = QBarCategoryAxis()
            axis_x.append(labels)
            chart.addAxis(axis_x, Qt.AlignBottom)
            series.attachAxis(axis_x)
            axis_y = QValueAxis()
            chart.addAxis(axis_y, Qt.AlignLeft)
            series.attachAxis(axis_y)
            chart.legend().setVisible(False)
            cv.setChart(chart)
            lay.addWidget(cv, 1)
        else:
            lay.addWidget(
                QLabel(
                    "当前环境未包含 PySide2.QtCharts，已使用内置 QPainter 绘图（功能等价示意）。"
                )
            )
            lay.addWidget(SimpleStaticBarChart(labels, values), 1)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
