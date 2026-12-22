from PyQt6.QtCore import Qt, pyqtSignal, QDir, QFileInfo
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
                              QListWidget, QListWidgetItem, QApplication, QStyle,
                              QFileDialog, QMessageBox, QDialog, QLineEdit, QInputDialog)
from PyQt6.QtGui import QFont
import qtawesome as qta

from helper.i18n import t
from ui.widgets.FloatingActionButton import FloatingActionButton
from ui.dialogs.DialogSaveAs import DialogSaveAs
from functools import partial


class TableLinkedICs(QWidget):
    viewTriggered = pyqtSignal(int)
    unlinkTriggered = pyqtSignal(int)
    isolateRequestTriggered = pyqtSignal(int)
    newLinkTriggered = pyqtSignal(int)

    def __init__(self, parent=None, icsId: list[str] = [], canView: bool = True, canLink: bool = False, canUnlink: bool = True, canIsolateRequest: bool = True):
        super().__init__(parent)

        self.icsId = []
        self.canView = canView
        self.canLink = canLink
        self.canUnlink = canUnlink
        self.canIsolateRequest = canIsolateRequest

        _lyt = QVBoxLayout(self)
        self._lytIcRows = QVBoxLayout()

        _lyt.addWidget(QLabel(f"<b>{t('Linked ICs')}</b>", font=QFont("Helvetica", 14)))
        _lyt.addLayout(self._lytIcRows)
        _lyt.addStretch(1)

        if not icsId:
            lblEmpty = QLabel(f"There's no linked ICs.")
            lblEmpty.setWordWrap(True)
            lblEmpty.setAlignment(Qt.AlignmentFlag.AlignJustify)
            self._lytIcRows.addWidget(lblEmpty, alignment=Qt.AlignmentFlag.AlignCenter, stretch=1)
        else:
            for icId in icsId:
                self.addLinkedIcRow(icId)

        if canLink:
            self.btnNewIcLinkFAB = FloatingActionButton(self, iconName='link')
            self.btnNewIcLinkFAB.setToolTip(t('Link New IC'))
            self.btnNewIcLinkFAB.triggered.connect(self._linkNewIC)


    def addLinkedIcRow(self, icId):
        self.icsId.append(icId)
        self._lytIcRows.addWidget(self._icLinkRow(icId))

    def removeLinkedIcRow(self, icId):
        try:
            idx = self.icsId.index(icId)
            self.icsId.pop(idx)
            self._lytIcRows.takeAt(idx).widget().deleteLater()
        except:
            print(f'IC# {icId} not found.')

    def _linkNewIC(self):
        """Prompt for an IC number and link it to this PTW.

        Slot for the "Link New IC" button click. Rejects duplicates already in
        ptw.linked_ics; on success, closes this dialog (the caller must reopen
        it to see the updated linkage).
        """
        icId, ok = QInputDialog.getText(self, t('Link New IC'), t('IC #:'))
        if not ok or not icId.strip():
            return
        try:
            icId = int(icId.strip())
        except:
            QMessageBox.warning(self, t("Error"), t("Please enter valid number."))
            return
        if icId in self.icsId:
            QMessageBox.warning(self, t("Already Linked"), t("IC #{0} is already linked to this PTW.").format(icId))
            return
        self.newLinkTriggered.emit(icId)


    def _icLinkRow(self, icId: str) -> QWidget:
        """Build one IC Linkage row: label plus View and (role-permitting)
        Request Isolate/Unlink buttons for the IC identified by icId. Unlink is
        enabled only while ic.canUnlinkPTW(self.ptw) allows it (that IC not yet
        isolated/closed/requested to close, and this PTW approved-not-running or
        fully held)."""

        lbl = QLineEdit(f"IC #{icId}")
        lbl.setReadOnly(True)
        lbl.setCursorPosition(0)
    
        row = QWidget()
        lyt = QHBoxLayout(row)
        lyt.setContentsMargins(0, 0, 0, 0)
        lyt.addWidget(lbl, stretch=1)

        btnView = QPushButton(t("View"))
        btnRequestIsolate = QPushButton(t("Request Isolate"))
        btnUnlink = QPushButton(t("Unlink"))

        btnView.setProperty('iconName', 'eye')
        btnRequestIsolate.setProperty('iconName', 'unlock-keyhole')
        btnUnlink.setProperty('iconName', 'unlink')

        btnRequestIsolate.setEnabled(self.canIsolateRequest)
        btnUnlink.setEnabled(self.canUnlink)
        
        btnView.clicked.connect(lambda: self.viewTriggered.emit(int(icId)))
        btnRequestIsolate.clicked.connect(lambda: self.isolateRequestTriggered.emit(int(icId)))
        btnUnlink.clicked.connect(lambda: self.unlinkTriggered.emit(int(icId)))

        if self.canView:
            lyt.addWidget(btnView)
        if self.canIsolateRequest:
            lyt.addWidget(btnRequestIsolate)
        if self.canUnlink:
            lyt.addWidget(btnUnlink)
        
        return row
