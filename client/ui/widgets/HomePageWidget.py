import math
from functools import partial
from typing import Optional, Sequence

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                              QLabel, QPushButton, QSizePolicy)

from models.Statistics import Statistics
from ui.widgets.DonutChart import DonutChart
from helper.i18n import t


class HomePageWidget(QWidget):
    """Home dashboard: welcome header + a grid of donut charts.

    Charts are added through the API (`addChart`, `setCharts`, ...); the grid's
    rows/columns are recomputed automatically from the chart count.

    Signals:
        profileSettingsRequest(): the welcome name was clicked.
        chartClicked(chartIdx): any segment/legend row of that chart was clicked.
        chartItemClicked(chartIdx, itemName): same, with the clicked item's name.
        chartSegmentClicked(chartIdx, segmentIdx): same, with the segment index.
    """
    profileSettingsRequest = pyqtSignal()
    chartClicked = pyqtSignal(int)
    chartItemClicked = pyqtSignal(int, str)
    chartSegmentClicked = pyqtSignal(int, int)

    CHART_SPACING = 20

    def __init__(self, userFullname: str, userRole: str, statistics: list[Statistics] = [], parent=None):
        super().__init__(parent)

        self.userFullname = userFullname
        self.userRole = userRole
        self.statistics: list[Statistics] = []
        self._charts: list[DonutChart] = []
        self._gridRows = 0
        self._gridCols = 0

        lyt = QVBoxLayout()
        self.setLayout(lyt)

        lytWelcomeHeader = QHBoxLayout()
        self._lytCharts = QGridLayout()
        self._lytCharts.setSpacing(self.CHART_SPACING)

        lblWelcome = QLabel(t("Welcome back,"))
        self.btnWelcomeName = QPushButton()

        lblWelcome.setProperty('textSize', 'super-large')
        self.btnWelcomeName.setProperty('textSize', 'super-large')
        self.btnWelcomeName.setProperty('class', 'hyperlink')
        self.btnWelcomeName.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnWelcomeName.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._refreshWelcomeName()

        lytWelcomeHeader.addStretch()
        lytWelcomeHeader.addWidget(lblWelcome)
        lytWelcomeHeader.addWidget(self.btnWelcomeName)
        lytWelcomeHeader.addStretch()

        lyt.addSpacing(10)
        lyt.addLayout(lytWelcomeHeader)
        lyt.addLayout(self._lytCharts, 1)
        self.btnWelcomeName.clicked.connect(lambda: self.profileSettingsRequest.emit())

        self.setCharts(statistics)

    def _refreshWelcomeName(self):
        self.btnWelcomeName.setText(t(self.userRole) + ' ' + self.userFullname.upper() + '!')

    def setUserFullname(self, fullname: str):
        self.userFullname = fullname
        self._refreshWelcomeName()

    def setUserRole(self, role: str):
        self.userRole = role
        self._refreshWelcomeName()

    def chartsCount(self) -> int:
        return len(self._charts)

    def chart(self, idx: int) -> Optional[DonutChart]:
        """The chart widget at `idx` (e.g. to customize it), or None if out of range."""
        return self._charts[idx] if 0 <= idx < len(self._charts) else None

    def addChart(self, statistics: Statistics, colors: list[QColor] = DonutChart.DEFAULT_COLOR_CYCLE):
        """Append a chart for `statistics` (optional custom color cycle)."""
        chart = DonutChart(statistics, colors)
        chart.segmentClicked.connect(partial(self._onSegmentClicked, chart))
        self._charts.append(chart)
        self.statistics.append(statistics)
        self._relayout()
        return len(self._charts) - 1

    def setCharts(self, statistics: list[Statistics]):
        """Replace all charts with one per given Statistics (default colors)."""
        self.clear()
        for stats in statistics:
            self._addChartNoLayout(stats)
        self._relayout()

    def setChartStatistics(self, idx: int, statistics: Statistics):
        """Swap the data of the chart at `idx`."""
        if not 0 <= idx < len(self._charts):
            return
        self.statistics[idx] = statistics
        self._charts[idx].setStatistics(statistics)

    def refreshChart(self, idx: int):
        """Redraw chart `idx` after its Statistics object was mutated."""
        if 0 <= idx < len(self._charts):
            self._charts[idx].refresh()

    def removeChart(self, idx: int):
        if not 0 <= idx < len(self._charts):
            return
        chart = self._charts.pop(idx)
        self.statistics.pop(idx)
        self._lytCharts.removeWidget(chart)
        chart.setParent(None)
        chart.deleteLater()
        self._relayout()

    def clear(self):
        """Remove all charts."""
        for chart in self._charts:
            self._lytCharts.removeWidget(chart)
            chart.setParent(None)
            chart.deleteLater()
        self._charts.clear()
        self.statistics.clear()
        self._relayout()

    def _addChartNoLayout(self, statistics: Statistics):
        chart = DonutChart(statistics)
        chart.segmentClicked.connect(partial(self._onSegmentClicked, chart))
        self._charts.append(chart)
        self.statistics.append(statistics)

    @staticmethod
    def optimumGridSize(count: int) -> tuple[int, int]:
        """(rows, cols) that best fill the space for `count` charts: near-square, wider than tall.

        1 -> 1x1, 2 -> 1x2, 3-4 -> 2x2, 5-6 -> 2x3, 7-9 -> 3x3, ...
        """
        if count <= 0:
            return 0, 0
        cols = math.ceil(math.sqrt(count))
        rows = math.ceil(count / cols)
        return rows, cols

    def _relayout(self):
        """Re-place all charts in the grid and give every row/column equal stretch."""
        while self._lytCharts.count():
            self._lytCharts.takeAt(0)
        for r in range(self._gridRows):
            self._lytCharts.setRowStretch(r, 0)
        for c in range(self._gridCols):
            self._lytCharts.setColumnStretch(c, 0)

        rows, cols = self.optimumGridSize(len(self._charts))
        for i, chart in enumerate(self._charts):
            self._lytCharts.addWidget(chart, i // cols, i % cols)
        for r in range(rows):
            self._lytCharts.setRowStretch(r, 1)
        for c in range(cols):
            self._lytCharts.setColumnStretch(c, 1)
        self._gridRows, self._gridCols = rows, cols

    def _onSegmentClicked(self, chart: DonutChart, segmentIdx: int):
        # Look the chart's index up at click time so it stays correct after removals.
        idx = self._charts.index(chart)
        self.chartClicked.emit(idx)
        self.chartSegmentClicked.emit(idx, segmentIdx)
        labels = self.statistics[idx].getItemsLabels()
        if 0 <= segmentIdx < len(labels):
            self.chartItemClicked.emit(idx, labels[segmentIdx])
