from typing import Callable

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
                              QLineEdit, QMessageBox, QInputDialog)
import qtawesome as qta

from ui.widgets.FloatingActionButton import FloatingActionButton
from GlobalData import globalData
from helper.i18n import t


class TableLinkedPTWs(QWidget):
    """"Linked PTWs" tab: one row per linked PTW (label + View + Unlink buttons).

    The widget only handles display and input; the owner does the actual work by
    connecting to the signals (each carries the PTW number).
    """
    viewTriggered = pyqtSignal(int)
    unlinkTriggered = pyqtSignal(int)
    newLinkTriggered = pyqtSignal(int)

    def __init__(self, parent=None, ptwsId: list = None, canView: bool = True, canUnlink: bool = True, canLink: bool = True):
        """ptwsId: linked PTW numbers. canUnlink: whether Unlink buttons are shown at all
        (role-based). unlinkEnabled: optional fn(ptw or None) -> bool deciding per row whether
        Unlink is enabled (default: always). linkDialogTitle: title of the prompt in promptLinkNew()."""
        super().__init__(parent)

        self.ptwsId = []
        self.canView = canView
        self.canUnlink = canUnlink
        self.canLink = canLink

        _lyt = QVBoxLayout(self)
        self._lytPtwRows = QVBoxLayout()

        _lyt.addWidget(QLabel(f"<b>{t('Linked PTWs')}</b>", font=QFont("Helvetica", 14)))
        _lyt.addLayout(self._lytPtwRows)
        _lyt.addStretch(1)

        ids = [p for p in (ptwsId or []) if p]
        if not ids:
            self._lytPtwRows.addWidget(QLabel(t("No linked PTWs.")))
        else:
            for ptwId in ids:
                self.addLinkedPtwRow(ptwId)

        if canLink:
            self.btnNewPtwLinkFAB = FloatingActionButton(self, iconName='link')
            self.btnNewPtwLinkFAB.setToolTip(t('Link New PTW'))
            self.btnNewPtwLinkFAB.triggered.connect(self._linkNewPTW)

    def addLinkedPtwRow(self, ptwId: str):
        ptwId = str(ptwId)
        self.ptwsId.append(ptwId)
        self._lytPtwRows.addWidget(self._ptwLinkRow(ptwId))

    def removeLinkedPtwRow(self, ptwId: str):
        try:
            idx = self.ptwsId.index(str(ptwId))
            self.ptwsId.pop(idx)
            self._lytPtwRows.takeAt(idx).widget().deleteLater()
        except:
            print(f'PTW# {ptwId} not found.')

    def _linkNewPTW(self):
        """Prompt for an PTW number and link it to this IC.

        Slot for the "Link New PTW" button click. Rejects duplicates already in
        ic.linked_ptws; on success, closes this dialog (the caller must reopen
        it to see the updated linkage).
        """
        ptwId, ok = QInputDialog.getText(self, t('Link New PTW'), t('PTW #:'))
        if not ok or not ptwId.strip():
            return
        try:
            ptwId = int(ptwId.strip())
        except ValueError:
            QMessageBox.warning(self, t("Error"), t("Please enter valid number."))
            return
        if str(ptwId) in [str(p) for p in self.ptwsId]:
            QMessageBox.warning(self, t("Already Linked"), t("PTW #{0} is already linked to this IC.").format(ptwId))
            return
        self.newLinkTriggered.emit(ptwId)

    def _ptwLinkRow(self, ptwId) -> QWidget:
        """Build one row: read-only label (PTW id plus running status, if the PTW is found
        among active/archived PTWs) with View and (if canUnlink) Unlink buttons."""
        ptw = globalData.allPTWs.get(int(ptwId)) or globalData.archivedPTWs.get(int(ptwId))
        label = f"PTW #{ptwId} — {ptw.running_status}" if ptw else f"PTW #{ptwId}"

        lbl = QLineEdit(label)
        lbl.setReadOnly(True)
        lbl.setCursorPosition(0)

        row = QWidget()
        lyt = QHBoxLayout(row)
        lyt.setContentsMargins(0, 0, 0, 0)
        lyt.addWidget(lbl, stretch=1)

        if self.canView:
            btnView = QPushButton(t("View"))
            btnView.setProperty('iconName', 'eye')
            btnView.clicked.connect(lambda _=False, i=int(ptwId): self.viewTriggered.emit(i))
            lyt.addWidget(btnView)
        if self.canUnlink:
            btnUnlink = QPushButton(t("Unlink"))
            btnUnlink.setProperty('iconName', 'unlink')
            btnUnlink.setEnabled(True)
            btnUnlink.clicked.connect(lambda _=False, i=int(ptwId): self.unlinkTriggered.emit(i))
            lyt.addWidget(btnUnlink)

        return row
