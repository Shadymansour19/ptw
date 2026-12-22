import qtawesome as qta
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QToolButton, QWidget, QSizePolicy)



class ExpandableWidget(QWidget):
    expansionChanged = pyqtSignal(bool)

    def __init__(self, title: str, content: QWidget, headerExtra: QWidget = None, defaultExpanded: bool = True, parent=None) -> QWidget:
        """A header row — toggle button, optionally with a trailing widget (e.g. "Close All")
        pinned to its right — that shows/hides `content` below it. `headerExtra` stays in the
        header row itself, so it's reachable even while `content` is collapsed. Starts expanded
        """
        super().__init__(parent)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty('class', 'expandable-widget')
        self.setContentsMargins(0, 6, 0, 6)
        content.setProperty('transparent', True)

        lyt = QVBoxLayout(self)
        lyt.setProperty('transparent', True)
        lyt.setAlignment(Qt.AlignmentFlag.AlignTop)

        lytHeader = QHBoxLayout()
        lytHeader.setContentsMargins(4, 0, 4, 0)
        lytHeader.setProperty('transparent', True)
        
        lytContent = QHBoxLayout()
        lytContent.setContentsMargins(4, 0, 4, 0)
        lytContent.setProperty('transparent', True)
        
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)

        self.btnToggleSectionVisibility = QToolButton()
        self.btnToggleSectionVisibility.setCheckable(True)
        self.btnToggleSectionVisibility.setChecked(True)
        self.btnToggleSectionVisibility.setAutoRaise(True)
        self.btnToggleSectionVisibility.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btnToggleSectionVisibility.setProperty('iconName', 'arrow-down')
        self.btnToggleSectionVisibility.setProperty('skeleton', True)
        self.btnToggleSectionVisibility.setText(title)
        self.btnToggleSectionVisibility.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.btnToggleSectionVisibility.setProperty('class', 'show-hide-section')

        def onToggled(expanded):
            """Show/hide content and flip the chevron icon. Slot for btnToggle.toggled."""
            content.setVisible(expanded)
            line.setVisible(expanded)
            self.expansionChanged.emit(expanded)
            self.btnToggleSectionVisibility.setProperty('iconName', 'arrow-down' if expanded else 'arrow-right')
            self.btnToggleSectionVisibility.style().unpolish(self.btnToggleSectionVisibility)
            self.btnToggleSectionVisibility.style().polish(self.btnToggleSectionVisibility)

        self.btnToggleSectionVisibility.toggled.connect(onToggled)
        self.btnToggleSectionVisibility.setCursor(Qt.CursorShape.PointingHandCursor)

        lytHeader.addWidget(self.btnToggleSectionVisibility, stretch=1)
        if headerExtra:
            lytHeader.addWidget(headerExtra)

        lytContent.addWidget(content)
        
        lyt.addLayout(lytHeader)
        lyt.addWidget(line)
        lyt.addLayout(lytContent)
        if defaultExpanded:
            self.expand()
        else:
            self.collapse()


    def isExpanded(self) -> bool:
        return self.btnToggleSectionVisibility.isChecked()

    def expand(self):
        self.btnToggleSectionVisibility.setChecked(True)
    
    def collapse(self):
        self.btnToggleSectionVisibility.setChecked(False)
    
    def toggleExpanded(self):
        self.btnToggleSectionVisibility.toggle()
    
        