"""Reusable clickable/hoverable donut-chart widget.

`DonutChart` (title + ring + legend) is fed a `Statistics` object. Clicking a
ring segment or a legend row emits `segmentClicked(index)`, where `index` is the
position of the item in `Statistics.itemCount` (dict insertion order).

Hovering a ring segment highlights its legend row, and hovering a legend row
highlights its ring segment (both behave as if hovered at the same time).
"""
import math
from typing import Optional, Sequence

from PyQt6.QtCore import Qt, QRectF, QPointF, QSize, pyqtSignal
from PyQt6.QtGui import QPainter, QPainterPath, QColor, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                              QSizePolicy, QGraphicsOpacityEffect)

from models.Statistics import Statistics


RING_MAX_SIDE = 420


class _Ring(QWidget):
    """The painted donut ring: draws segments and handles hover/click hit-testing.

    Signals:
        segmentClicked(int): index of the clicked segment.
        hoverChanged(int): index of the segment under the mouse, -1 when none.
            Emitted only for real mouse hover, not for `setHoverIndex`.
    """

    segmentClicked = pyqtSignal(int)
    hoverChanged = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._labels: list[str] = []
        self._counts: list[int] = []
        self._colors: list[QColor] = []
        self._hoverIndex: Optional[int] = None
        self.setProperty('class', 'donut-chart-ring')
        self.setMouseTracking(True)
        self.setMinimumSize(200, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self):
        return QSize(280, 280)

    def skeletonPath(self) -> QPainterPath:
        rect, outerR, innerR = self._geometry()
        path = self._segmentPath(rect, outerR, innerR, 0, 359.99)

        gap = outerR * 0.08
        r = innerR - gap
        c = rect.center()
        disc = QPainterPath()
        disc.addEllipse(c, r, r)
        path.addPath(disc)
        return path

    def setData(self, labels: list[str], counts: list[int], colors: list[QColor]):
        """Replace the drawn data (parallel lists), clear hover state, and repaint."""
        self._labels = labels
        self._counts = counts
        self._colors = colors
        self._hoverIndex = None
        self.setToolTip("")
        self.unsetCursor()
        self.update()

    def setHoverIndex(self, index: Optional[int]):
        """Highlight a segment from outside (e.g. legend hover). Does not emit `hoverChanged`."""
        if index == self._hoverIndex:
            return
        self._hoverIndex = index
        self.update()

    def _total(self) -> int:
        return sum(self._counts)

    def _geometry(self):
        """Ring rect (centered, capped at RING_MAX_SIDE) and outer/inner radii (inner = 0.55 * outer)."""
        side = max(min(min(self.width(), self.height()) - 4, RING_MAX_SIDE), 20)
        rect = QRectF(0, 0, side, side)
        rect.moveCenter(QPointF(self.width() / 2, self.height() / 2))
        outerR = side / 2
        innerR = outerR * 0.55
        return rect, outerR, innerR

    def _cumulativeAngles(self):
        """Return [(startAngle, span, index)] in degrees, clockwise from the top, plus the total."""
        total = self._total()
        result = []
        if total <= 0:
            return result, total
        start = 0.0
        for i, count in enumerate(self._counts):
            span = 360.0 * (max(count, 0) / total)
            result.append((start, span, i))
            start += span
        return result, total

    def _segmentPath(self, rect, outerR, innerR, phiStart, phiSpan):
        """Donut-wedge path; angles are clockwise-from-top, converted to Qt's arc convention."""
        center = rect.center()
        outerRect = QRectF(center.x() - outerR, center.y() - outerR, outerR * 2, outerR * 2)
        innerRect = QRectF(center.x() - innerR, center.y() - innerR, innerR * 2, innerR * 2)
        qtStart = 90 - phiStart
        qtSpan = -phiSpan
        path = QPainterPath()
        path.arcMoveTo(outerRect, qtStart)
        path.arcTo(outerRect, qtStart, qtSpan)
        path.arcTo(innerRect, qtStart + qtSpan, -qtSpan)
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect, outerR, innerR = self._geometry()
        angles, total = self._cumulativeAngles()

        if total <= 0:
            path = self._segmentPath(rect, outerR, innerR, 0, 359.99)
            painter.fillPath(path, QColor(128, 128, 128, 60))
        else:
            for start, span, i in angles:
                if span <= 0:
                    continue
                color = QColor(self._colors[i])
                if self._hoverIndex is not None:
                    if i == self._hoverIndex:
                        color = color.lighter(120)
                    else:
                        color.setAlphaF(0.35)   # dim the other segments
                
                painter.fillPath(self._segmentPath(rect, outerR, innerR, start, span), color)

        painter.setPen(self.palette().windowText().color())
        font = QFont(self.font())
        font.setBold(True)
        font.setPointSize(max(int(innerR * 0.35), 14))
        painter.setFont(font)
        centerRect = QRectF(rect.center().x() - innerR, rect.center().y() - innerR, innerR * 2, innerR * 2)
        painter.drawText(centerRect, Qt.AlignmentFlag.AlignCenter, str(total) if total > 0 else "No\nData")

    def _angleAt(self, pos):
        """Angle (degrees clockwise from top) of a widget-local position, or None if off the ring band."""
        rect, outerR, innerR = self._geometry()
        center = rect.center()
        dx = pos.x() - center.x()
        dy = pos.y() - center.y()
        r = math.hypot(dx, dy)
        if r < innerR or r > outerR:
            return None
        theta = math.degrees(math.atan2(dx, -dy))
        if theta < 0:
            theta += 360
        return theta

    def _indexAt(self, pos) -> Optional[int]:
        """Index of the segment at a position, or None."""
        theta = self._angleAt(pos)
        if theta is None:
            return None
        angles, _ = self._cumulativeAngles()
        for start, span, i in angles:
            if start <= theta < start + span:
                return i
        return None

    def mouseMoveEvent(self, event):
        index = self._indexAt(event.position())
        if index != self._hoverIndex:
            self._hoverIndex = index
            self.update()
            self.hoverChanged.emit(-1 if index is None else index)
        if index is not None:
            total = self._total()
            pct = (self._counts[index] / total * 100) if total else 0
            self.setToolTip(f"{self._labels[index]}: {self._counts[index]} ({pct:.0f}%)")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setToolTip("")
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hoverIndex is not None:
            self._hoverIndex = None
            self.update()
            self.hoverChanged.emit(-1)
        self.unsetCursor()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            index = self._indexAt(event.position())
            if index is not None:
                self.segmentClicked.emit(index)
        super().mousePressEvent(event)


class _LegendRow(QPushButton):
    """One legend entry: colored dot + "label — count (pct%)".

    Signals:
        segmentClicked(int): this row's index, on click.
        hoverChanged(int): this row's index on mouse enter, -1 on mouse leave.

    QSS: besides the native `:hover`, the row exposes a dynamic `hovered`
    property (set when its ring segment is hovered), so style both:
        QPushButton[class="chart-legend"]:hover,
        QPushButton[class="chart-legend"][hovered="true"] { ... }
    """

    segmentClicked = pyqtSignal(int)
    hoverChanged = pyqtSignal(int)

    def __init__(self, index: int, label: str, count: int, percent: float, color: QColor, parent=None):
        super().__init__(parent)
        self._index = index

        pix = QPixmap(12, 12)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(0, 0, 12, 12)
        p.end()

        self.setIcon(QIcon(pix))
        self.setIconSize(QSize(12, 12))
        self.setText(f"  {label} — {count} ({percent:.0f}%)")
        self.setFlat(True)
        self.setEnabled(count > 0)
        if count > 0:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda: self.segmentClicked.emit(self._index))
        self.setProperty('class', 'chart-legend')
        self.setProperty('hovered', False)
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(1.0 if count > 0 else 0.5)
        self.setGraphicsEffect(effect)

    def setHighlighted(self, on: bool):
        """Apply/remove the QSS `hovered` state (used when the ring segment is hovered)."""
        if self.property('hovered') == on:
            return
        self.setProperty('hovered', on)
        self.style().unpolish(self)
        self.style().polish(self)

    def enterEvent(self, event):
        self.hoverChanged.emit(self._index)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hoverChanged.emit(-1)
        super().leaveEvent(event)


class DonutChart(QWidget):
    """Donut chart: optional title, clickable ring, and legend column.

    Signals:
        segmentClicked(int): index of the clicked segment/legend row, i.e. its
            position in `Statistics.itemCount`.
    """


    # Default categorical palette, used by any chart that isn't given its own colors.
    DEFAULT_COLOR_CYCLE: list[QColor] = [
        QColor(c) for c in
        ['#2a78d6', '#1baf7a', '#eda100', '#008300', '#4a3aa7', '#e34948', '#e87ba4', '#eb6834']
    ]

    segmentClicked = pyqtSignal(int)

    def __init__(self, statistics: Statistics = None, colors: list[QColor] = DEFAULT_COLOR_CYCLE, parent=None):
        """
        Args:
            statistics: data to show (can also be set later via `setStatistics`).
            colors: optional custom color cycle; falls back to DEFAULT_COLOR_CYCLE.
        """
        super().__init__(parent)
        self._statistics: Statistics = statistics
        self._colors: list[QColor] = colors
        self._legendRows: list[_LegendRow] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty('class', 'chart-card')

        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        self._lblTitle = QLabel()
        self._lblTitle.setProperty('textSize', 'large')
        self._lblTitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lblTitle.setVisible(False)
        layout.addWidget(self._lblTitle)

        # Cap height to what a maxed-out ring needs so extra space collects outside the chart.
        self.setMaximumHeight(self._lblTitle.sizeHint().height() + layout.spacing() + RING_MAX_SIDE + 10)

        body = QHBoxLayout()
        body.setSpacing(16)
        self._ring = _Ring()
        self._ring.setProperty('skeleton', True)
        self._ring.segmentClicked.connect(self.segmentClicked)
        self._ring.hoverChanged.connect(self._onHoverChanged)
        body.addWidget(self._ring, 2)

        self._legendContainer = QWidget()
        self._legendLayout = QVBoxLayout(self._legendContainer)
        self._legendLayout.setContentsMargins(0, 0, 0, 0)
        self._legendLayout.setSpacing(2)
        body.addWidget(self._legendContainer, 1)

        layout.addLayout(body, 1)

        self.setColors(colors)
        if statistics is not None:
            self.setStatistics(statistics)

    def setColors(self, colors: list[QColor] = DEFAULT_COLOR_CYCLE):
        self._colors = colors 
        self.refresh()

    def setStatistics(self, statistics: Statistics):
        self._statistics = statistics
        self.refresh()

    def _onHoverChanged(self, index: int):
        """Mirror a hover (from ring or legend; -1 = none) onto both the ring and the legend rows."""
        self._ring.setHoverIndex(None if index < 0 else index)
        for i, row in enumerate(self._legendRows):
            row.setHighlighted(i == index)

    def refresh(self):
        """Rebuild ring, title and legend from the current statistics. Call after mutating them."""
        if self._statistics is None:
            return

        labels = self._statistics.getItemsLabels() 
        counts = [self._statistics.getItemCount(label) for label in labels]
        colors = [self._colors[i % len(self._colors)] for i in range(len(labels))]

        title = self._statistics.title if self._statistics else ""
        self._lblTitle.setText(title)
        self._lblTitle.setVisible(bool(title))

        self._ring.setData(labels, counts, colors)

        while self._legendLayout.count():
            item = self._legendLayout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._legendRows.clear()

        total = sum(c for c in counts)
        self._legendLayout.addStretch()
        for i, (label, count, color) in enumerate(zip(labels, counts, colors)):
            percentage = (count / total * 100) if total else 0
            row = _LegendRow(i, label, count, percentage, color)
            row.setProperty('skeleton', True)
            row.segmentClicked.connect(self.segmentClicked)
            row.hoverChanged.connect(self._onHoverChanged)
            self._legendRows.append(row)
            self._legendLayout.addWidget(row)
        self._legendLayout.addStretch()
