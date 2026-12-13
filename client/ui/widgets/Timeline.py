from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                              QLabel, QScrollArea, )
import qtawesome as qta



class TimelineEntry:
    def __init__(self, isHeader: bool = False, state: str = None, content: str = ''):
        self.isHeader = isHeader
        self.state = state
        self.content = content


class TimelineEntryWidget(QWidget):
    """One row of a `Timeline`: a colored dot on a vertical rail (connected to the next
    entry's dot by a line, unless it's the last one) alongside an arbitrary content
    widget."""

    RAIL_WIDTH = 20
    GAP = 26

    def __init__(self, entry: TimelineEntry, isLast: bool = False, parent=None):
        """Lay out the rail (dot, plus a connecting line unless `isLast`) next to
        `contentWidget`, with `color` filling the dot."""
        super().__init__(parent)
        lyt = QHBoxLayout(self)
        lyt.setContentsMargins(0, 0, 0, 0)
        lyt.setSpacing(10)

        rail = QWidget()
        rail.setFixedWidth(self.RAIL_WIDTH)
        railLyt = QVBoxLayout(rail)
        railLyt.setContentsMargins(0, 4, 0, 0)
        railLyt.setSpacing(0)

        dot = QFrame()
        dot.setProperty('class', 'timeline-header-dot' if entry.isHeader else 'timeline-dot')
        if entry.state:
            dot.setProperty('state', entry.state)
        railLyt.addWidget(dot, alignment=Qt.AlignmentFlag.AlignHCenter)

        if not isLast:
            line = QFrame()
            line.setProperty('class', 'timeline-line')
            railLyt.addWidget(line, stretch=1, alignment=Qt.AlignmentFlag.AlignHCenter)
        else:
            railLyt.addStretch(1)

        content = QLabel(entry.content)
        content.setWordWrap(True)
        content.setProperty('class', 'timeline-header' if entry.isHeader else 'timeline-entry')
        if entry.state:
            content.setProperty('state', entry.state)

        # The gap lives in the content column (not as a margin on this row) so the
        # rail's line stretches through it uninterrupted, connecting to the next dot.
        contentCol = QWidget()
        contentColLyt = QVBoxLayout(contentCol)
        contentColLyt.setContentsMargins(0, 0, 0, 0)
        contentColLyt.setSpacing(0)
        contentColLyt.addWidget(content)
        if not isLast:
            contentColLyt.addSpacing(self.GAP)

        lyt.addWidget(rail)
        lyt.addWidget(contentCol, stretch=1)


class Timeline(QWidget):
    """Scrollable vertical timeline of colored dots and content widgets, used to render
    approval/isolation history panes (see DialogPTW/DialogIC via TabbedDialog). Shows
    `emptyText` in place of the rail when there are no entries."""

    def __init__(self, title: str, entries: list[TimelineEntry], parent=None):
        """Build a `TimelineEntryWidget` row for each `entry` in `entries` in order"""
        super().__init__(parent)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty('class', 'timeline-card')
        self.setContentsMargins(2, 6, 2, 6)

        lblTitle = QLabel(title + ' Timeline')
        lblTitle.setProperty('class', 'timeline-title')

        lyt = QVBoxLayout(self)
        lyt.addWidget(lblTitle)

        scrollAreaEntries = QScrollArea()
        scrollAreaEntries.setProperty('transparent', True)
        scrollAreaEntries.setWidgetResizable(True)
        scrollAreaEntries.setFrameShape(QFrame.Shape.NoFrame)
        scrollAreaEntries.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        scrollAreaEntriesWidget = QWidget()
        scrollAreaEntriesWidget.setProperty('transparent', True)

        lytTimelineEntries = QVBoxLayout(scrollAreaEntriesWidget)
        lytTimelineEntries.setSpacing(0)
        
        if not entries:
            lblEmpty = QLabel(f"There's no {title.lower()} history at the moment.")
            lblEmpty.setWordWrap(True)
            lblEmpty.setAlignment(Qt.AlignmentFlag.AlignJustify)
            lytTimelineEntries.addWidget(lblEmpty, alignment=Qt.AlignmentFlag.AlignCenter)
        else:
            for i, entry in enumerate(entries):
                lytTimelineEntries.addWidget(TimelineEntryWidget(entry, isLast=(i == len(entries) - 1)))
            lytTimelineEntries.addStretch(1)

        scrollAreaEntries.setWidget(scrollAreaEntriesWidget)
        lyt.addWidget(scrollAreaEntries)
