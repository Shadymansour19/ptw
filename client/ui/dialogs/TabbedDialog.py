"""Shared tabbed-dialog infrastructure used by DialogPTW/DialogIC.

Owns the mechanics common to both dialogs: the colored tab bar of icon+label
QToolButtons driving a QStackedWidget, the Back/Next/Finish/Cancel button row, and
tab-bar recoloring with automatically readable text/icon colors. Subclasses embed
these pieces into their own layout and supply the actual tab content.
"""

from functools import partial

from PyQt6.QtCore import QSize, QTimer, Qt
from PyQt6.QtGui import QColor, QCursor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QDialog, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QSizePolicy, QPushButton, QToolButton)
import qtawesome as qta

from ui.widgets.UiUtils import lightenColor, bestForegroundColor
from helper.i18n import t, is_rtl


class TabbedDialog(QDialog):
    """
    Base class for dialogs whose content is organized as a colored bar of icon+label
    QToolButtons driving a QStackedWidget (see DialogPTW, DialogIC). Provides:

      - `self.tabsContainer` / `self.stack` / `self.tabsBtnsMap`, built here so subclasses
        just place them in their own layout;
      - `addTab()` to register a page and its QToolButton together;
      - `setTabBarColor()` to recolor the bar and automatically pick readable text/icon
        colors for both the selected and unselected QToolButtons against it;
      - `self.btnBack` / `self.btnNext` / `self.btnFinish` / `self.btnCancel`, wired to page
        the stack and accept/reject the dialog - `bottomButtonsLayout()` assembles them into
        a row for subclasses to drop into their own layout;
      - `stackTabChanged()`, keeping every QToolButton's selected/icon state (and the
        Back/Next buttons' enabled state) synced to the stack;
      - `self.btnFAB`, a floating action button pinned above the Back/Next/Finish/Cancel
        row (see `_updateFabPosition`) that fades to `_FAB_MIN_OPACITY` when the cursor is
        far from it and eases back to fully solid as the cursor nears it (see
        `_updateFabProximity` - same proximity effect as MainWindow's own FAB). Hidden by
        default; a subclass overrides `updateFabForTab()` to call `_setFabAction(icon,
        tooltip, callback)` for whichever of its tabs has an "add new" action (hiding it,
        via `_hideFab()`, for every other tab) - re-run automatically on every tab switch.
        A single shared Ctrl+N shortcut runs whatever action is currently configured (a
        no-op on a tab with none), so every tab's "add new" action is reachable the same
        way regardless of which one it is.

    Subclasses still own their overall QDialog layout, window flags/title, and the
    `stack.currentChanged` wiring (connect it to `stackTabChanged` and call it once after
    all tabs are added, exactly as before).
    """

    def __init__(self, parent=None):
        """Build the empty tab bar, stack, and Back/Next/Finish/Cancel buttons.

        Subclasses call this via super().__init__(), then populate tabs with
        addTab() and place tabsContainer/stack/bottomButtonsLayout() into their
        own layout.
        """
        super().__init__(parent)

        self.tabsContainer = QWidget()
        self.tabsContainer.setProperty('class', 'dialog-tab-container')
        self._tabsLyt = QHBoxLayout(self.tabsContainer)
        self._tabsLyt.setSpacing(2)
        # self._tabsLyt.setContentsMargins(8, 8, 8, 8)

        self._stack = QStackedWidget()
        self.tabsBtnsMap: dict[QToolButton, QWidget] = {}

        # qtawesome icons are plain pixmaps - Qt only auto-mirrors its own QStyle-drawn
        # standard icons for RTL, so a directional icon like a chevron has to be picked
        # by hand here to still point the way "back"/"next" actually lie on screen.
        self.btnBack = QPushButton(t('Back'))
        self.btnNext = QPushButton(t('Next'))
        self.btnFinish = QPushButton(t('Finish'))
        self.btnCancel = QPushButton(t('Cancel'))

        backIcon, nextIcon = ('arrow-right', 'arrow-left') if is_rtl() else ('arrow-left', 'arrow-right')
        self.btnBack.setProperty('iconName', backIcon)
        self.btnNext.setProperty('iconName', nextIcon)
        self.btnFinish.setProperty('iconName', 'check')
        self.btnCancel.setProperty('iconName', 'cancel')
        
        self.btnCancel.setProperty('class', 'danger')
        self.btnFinish.setProperty('class', 'primary')
        
        self.btnNext.clicked.connect(lambda: self._stack.setCurrentIndex(self._stack.currentIndex() + 1))
        self.btnBack.clicked.connect(lambda: self._stack.setCurrentIndex(self._stack.currentIndex() - 1))
        self.btnCancel.clicked.connect(self.reject)
        self.btnFinish.clicked.connect(self.accept)
        self._stack.currentChanged.connect(self.stackTabChanged)

        lyt = QVBoxLayout(self)
        self.setLayout(lyt)
        lyt.setContentsMargins(0, 0, 0, 0)

        lytBtns = QHBoxLayout()
        lytBtns.setContentsMargins(8, 8, 8, 8)
        lytBtns.addStretch()
        lytBtns.addWidget(self.btnBack, stretch=0)
        lytBtns.addWidget(self.btnNext, stretch=0)
        lytBtns.addWidget(self.btnFinish, stretch=0)
        lytBtns.addWidget(self.btnCancel, stretch=0)

        lyt.addWidget(self.tabsContainer)
        lyt.addWidget(self._stack, stretch=1)
        lyt.addLayout(lytBtns)


    def addTab(self, text: str, icon: str, page: QWidget) -> QToolButton:
        """Create a QToolButton for `page`, wire it to switch the stack to it, and append it
        to the bar. `page` must already be built - this only registers it as a tab."""

        btn = QToolButton(parent=self._stack)
        btn.setProperty('iconName', icon)
        btn.setIconSize(QSize(32, 32))
        btn.setText(text)
        btn.setProperty('class', 'dialog-tab-btn')
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        btn.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)

        btn.clicked.connect(partial(self._stack.setCurrentWidget, page))

        self._tabsLyt.addWidget(btn, stretch=1)
        self.tabsBtnsMap[btn] = page
        self._stack.addWidget(page)

        tabNum = self._stack.count()
        if tabNum <= 9:
            QShortcut(QKeySequence(f"Alt+{tabNum}"), self).activated.connect(partial(self._stack.setCurrentIndex, tabNum-1))
        
        return btn

    def setTabBarColor(self, bgColor: str):
        """Recolor the bar to `bgColor`, with an accent border and selected-tab background
        (auto-lightened unless `accentColor` is given), and recolor every registered
        QToolButton's text/icon so it stays readable: unselected against `bgColor`, selected
        against `accentColor`."""
        self.tabsContainer.setProperty('mainColor', bgColor)
        self.tabsContainer.style().unpolish(self.tabsContainer)
        self.tabsContainer.style().polish(self.tabsContainer)
        
        tabIdx = self._stack.currentIndex()
        for i, btn in enumerate(self.tabsBtnsMap.keys()):
            btn.setProperty("selected", i == tabIdx)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    
    def stackTabChanged(self):
        """Sync tab-button selection state and Back/Next enabled-state to the stack.

        Slot for stack.currentChanged (emitted whenever the current page changes,
        whether via a QToolButton click, Alt+N shortcut, or Back/Next): marks the
        QToolButton matching the new current index as selected (and every other one
        unselected), refreshes each button's icon/style accordingly, and enables
        Back/Next/Finish only when a previous/next page actually exists.
        """
        tabIdx = self._stack.currentIndex()
        for i, btn in enumerate(self.tabsBtnsMap.keys()):
            btn.setProperty("selected", i == tabIdx)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.btnNext.setEnabled(tabIdx < self._stack.count() - 1)
        self.btnBack.setEnabled(tabIdx > 0)
        self.btnFinish.setEnabled(tabIdx == self._stack.count() - 1)

