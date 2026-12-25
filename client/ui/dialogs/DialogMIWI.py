from PyQt6.QtCore import (
    Qt, pyqtSignal, pyqtSlot, QPropertyAnimation, QParallelAnimationGroup, 
    QEasingCurve, QUrl
)
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QScrollArea, QMessageBox,
    QWidget, QLabel, QPushButton, QFrame, QLineEdit, QGraphicsOpacityEffect
)
from PyQt6.QtMultimedia import QSoundEffect

from ui.widgets.DragAndDrop import DragAndDrop
from ui.dialogs.DialogUpload import DialogUpload
from helper.i18n import t


class DialogMIWI(QDialog):
    uploadRequest = pyqtSignal(list)            # list[tuple[localPath, saveName]]
    viewRequest = pyqtSignal(str)               # remoteName
    deleteRequest = pyqtSignal(str)             # remoteName
    uploadProgress = pyqtSignal(str, int)       # saveName, percent
    uploadFinished = pyqtSignal(str, str)       # saveName, error ('' = success)
    deleteFinished = pyqtSignal(str, str)       # remoteName, error ('' = success)

    COMPACT_FROM = 4                            # number of remote files that shrinks the drop area

    def __init__(self, parent=None, remoteNames: list[str] = []):
        super().__init__(parent)
        self.setWindowTitle(t('Department MIWIs'))

        self._remoteNames: set[str] = set()
        self._rows: dict[str, QWidget] = {}     # map remoteName to its row widget

        lyt = QVBoxLayout(self)
        lyt.setContentsMargins(8, 8, 8, 8)

        self._dropArea = DragAndDrop(extensions=['pdf'])
        self._dropArea.filesSelected.connect(self._handleFiles)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setMinimumHeight(240)

        container = QWidget()
        self._listLyt = QVBoxLayout(container)
        self._listLyt.setContentsMargins(0, 0, 0, 0)
        self._listLyt.setSpacing(6)
        self._listLyt.addStretch(1)  # keeps rows top-aligned

        self._lblRemoteNames = QLabel(t('MIWIs on the server:'))
        self._lblRemoteNames.hide()
        self._lblRemoteNames.setProperty('textSize', 'extra-large')

        self._scroll.setWidget(container)
        container.setProperty('transparent', True)
        self._scroll.setProperty('transparent', True)
        
        self._sndDelete = QSoundEffect(self)
        self._sndDelete.setSource(QUrl.fromLocalFile(':/sounds/delete.wav'))
        self._sndDelete.setVolume(0.4)

        self._sndError = QSoundEffect(self)
        self._sndError.setSource(QUrl.fromLocalFile(':/sounds/error.wav'))
        self._sndError.setVolume(0.4)

        
        lyt.addWidget(self._dropArea)
        lyt.addSpacing(8)
        lyt.addWidget(self._lblRemoteNames, stretch=0)
        lyt.addWidget(self._scroll, stretch=1)

        self.uploadFinished.connect(self._onUploadFinished)
        self.deleteFinished.connect(self._onDeleteFinished)

        for name in remoteNames:
            self.addRemoteFile(name, animate=True)

        self._refreshLayoutState()

    def addRemoteFile(self, remoteName: str, animate: bool = False):
        """Add a remote file row widget to the list if not already present."""
        if remoteName in self._remoteNames:
            return

        self._remoteNames.add(remoteName)

        row = QWidget()
        row.setProperty('transparent', True)

        rowLyt = QHBoxLayout(row)
        rowLyt.setContentsMargins(0, 0, 0, 0)
        rowLyt.setSpacing(4)

        lblName = QLineEdit(remoteName)
        lblName.setReadOnly(True)

        btnView = QPushButton(text=t('View'))
        btnView.setProperty('iconName', 'eye')
        btnView.setCursor(Qt.CursorShape.PointingHandCursor)
        btnView.clicked.connect(lambda _, n=remoteName: self.viewRequest.emit(n))

        btnDelete = QPushButton(text=t('Delete'))
        btnDelete.setProperty('iconName', 'trash')
        btnDelete.setCursor(Qt.CursorShape.PointingHandCursor)
        btnDelete.clicked.connect(lambda _, n=remoteName: self._onDelete(n))

        rowLyt.addWidget(lblName, stretch=1)
        rowLyt.addWidget(btnView)
        rowLyt.addWidget(btnDelete)

        # Insert right before the bottom stretch item
        self._listLyt.insertWidget(self._listLyt.count() - 1, row)
        self._rows[remoteName] = row
        self._refreshLayoutState()
        if animate:
            self._animateRow(row, appear=True)

    def removeRemoteFile(self, remoteName: str):
        """Animate a remote file row away (after server deletion succeeds)."""
        if remoteName not in self._remoteNames:
            return

        self._remoteNames.remove(remoteName)
        row = self._rows.pop(remoteName)

        def drop():
            self._listLyt.removeWidget(row)
            row.deleteLater()
            self._refreshLayoutState()

        self._animateRow(row, appear=False, onDone=drop)

    def _refreshLayoutState(self):
        """Shrink drop area when >= COMPACT_FROM files exist, and toggle list visibility."""
        count = len(self._remoteNames)
        self._dropArea.setCompact(count >= self.COMPACT_FROM)
        self._lblRemoteNames.setVisible(count > 0)
        self._scroll.setVisible(count > 0)

    def _animateRow(self, row: QWidget, appear: bool, onDone=None):
        """Grow + fade in, or fade + collapse out."""
        if appear:
            row.ensurePolished()
        height = row.sizeHint().height() if appear else row.height()

        effect = QGraphicsOpacityEffect(row)
        row.setGraphicsEffect(effect)

        group = QParallelAnimationGroup(row)
        for target, prop, full in ((row, b'maximumHeight', height), (effect, b'opacity', 1.0)):
            anim = QPropertyAnimation(target, prop, group)   # joins the group
            anim.setDuration(400 if appear else 350)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.setStartValue(type(full)(0) if appear else full)
            anim.setEndValue(full if appear else type(full)(0))

        def finished():
            if appear:
                row.setGraphicsEffect(None)
                row.setMaximumHeight(16777215)   # Qt's "no limit"
            if onDone:
                onDone()

        group.finished.connect(finished)
        group.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _onDelete(self, remoteName: str):
        reply = QMessageBox.warning(
            self,
            t('Confirm Delete'),
            t("Are you sure you want to delete '{name}'?\nThis action cannot be undone.").format(name=remoteName),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            if remoteName in self._rows:
                self._rows[remoteName].setEnabled(False)
            self.deleteRequest.emit(remoteName)

    @pyqtSlot(str, str)
    def _onUploadFinished(self, saveName: str, error: str):
        """Update remote names and UI whenever any parallel upload succeeds."""
        if not error:
            self.addRemoteFile(saveName, animate=True)

    @pyqtSlot(str, str)
    def _onDeleteFinished(self, remoteName: str, err: str):
        """Remove row on success, or re-enable row on failure."""
        if not err:
            self._sndDelete.play()
            self.removeRemoteFile(remoteName)
        elif remoteName in self._rows:
            self._sndError.play()
            self._rows[remoteName].setEnabled(True)

    def _handleFiles(self, paths: list[str]):
        taken = set(self._remoteNames)
        for other in self.findChildren(DialogUpload):
            taken |= other.pendingNames

        saveDialog = DialogUpload(
            self,
            localPaths=paths,
            title=t('Save MIWI as'),
            invalidNames=list(taken),
            extensions=['pdf']
        )
        saveDialog.uploadRequest.connect(self.uploadRequest)
        self.uploadProgress.connect(saveDialog.uploadProgress)
        self.uploadFinished.connect(saveDialog.uploadFinished)
        saveDialog.finished.connect(saveDialog.deleteLater)
        saveDialog.open()  # non-blocking, stays alive while hidden
