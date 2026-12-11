"""Small reusable UI building blocks and color helpers shared across the client's
dialogs: colored tab-bar buttons (`TabButton`) and the vertical timeline used to render
approval/isolation history panes (`Timeline`/`TimelineEntry`, see DialogPTW/DialogIC via
TabbedDialog)."""

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import (QToolButton, QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                              QLabel, QScrollArea, QSizePolicy)
from PyQt6.QtGui import QFont, QIcon, QColor
import qtawesome as qta


def lightenColor(color: QColor, amount: float = 0.4) -> QColor:
    """Blend `color` toward white by `amount` (0 = unchanged, 1 = pure white) and
    return the resulting QColor."""
    return QColor(
        int(color.red()   + (255 - color.red())   * amount),
        int(color.green() + (255 - color.green()) * amount),
        int(color.blue()  + (255 - color.blue())  * amount),
    )


def bestForegroundColor(bgColor: QColor) -> QColor:
    """Pick whichever of black/white reads better as text/icon color on top of `bgColor`,
    based on its perceived luminance (ITU-R BT.601 weights). Used to keep TabButton text
    legible against arbitrary, data-driven bar colors instead of a manually curated one."""
    luminance = 0.299 * bgColor.red() + 0.587 * bgColor.green() + 0.114 * bgColor.blue()
    return QColor('black') if luminance > 140 else QColor('white')


class TabButton(QToolButton):
    """Tab-bar button used by TabbedDialog: shows an optional qtawesome icon plus text,
    toggles a bold "selected" look, and can be recolored to contrast an arbitrary bar
    background via `setHighlightColor()`."""

    # Default look before any bar color has been applied (see setHighlightColor below) -
    # tracks the OS palette live, same as any other unstyled/theme-aware widget would.

    def __init__(self, parent = None, text = '', icon = ''):
        """Build the button with the given `text` and optional qtawesome `icon` name,
        using the default (palette-following) unselected style until a bar color is
        applied via `setHighlightColor()`."""
        super().__init__(parent)
        self.setText(text)
        self.iconName = icon
        self.icon = qta.icon(icon) if icon else None
        self.selection_icon = self.icon
        self.setProperty('class', 'dialog-tab-btn')
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(32, 32))
        # QToolButton defaults to a fixed horizontal size (clamped to its sizeHint).
        # MinimumExpanding keeps that computed size as a floor (so it never shrinks
        # narrower than its icon/text/padding need) while letting it grow to fill extra
        # bar width - see TabbedDialog.addTab, which gives each button an equal stretch.
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)

    def setIcon(self, isSelected):
        """Push the appropriate pre-colored icon for the button's current state: the
        selected-state icon when `isSelected` is True (falling back to the unselected
        one if none was set), the unselected icon otherwise, or a null icon if neither
        was set."""
        super().setIcon(self.selection_icon if isSelected and self.selection_icon else self.icon if self.icon else QIcon())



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
            lytTimelineEntries.addWidget(QLabel(f"There's no {title.lower()} history at the moment"), alignment=Qt.AlignmentFlag.AlignCenter)
        else:
            for i, entry in enumerate(entries):
                lytTimelineEntries.addWidget(TimelineEntryWidget(entry, isLast=(i == len(entries) - 1)))
            lytTimelineEntries.addStretch(1)

        scrollAreaEntries.setWidget(scrollAreaEntriesWidget)
        lyt.addWidget(scrollAreaEntries)