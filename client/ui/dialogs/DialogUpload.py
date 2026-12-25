import os

from PyQt6.QtCore import Qt, QRectF, pyqtSignal, pyqtSlot, QTimer, QUrl
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QLabel, QScrollArea, QWidget, QVBoxLayout, QFrame, QApplication, 
    QPushButton, QHBoxLayout, QCheckBox, QLineEdit, QStyle, QStyleOption, QToolButton
)
from PyQt6.QtMultimedia import QSoundEffect
from ui.widgets.ValidatedLineEdit import ValidatedLineEdit
from ui.widgets.FilePreview import FilePreview
from ui.widgets.DragAndDrop import DragAndDrop
from helper.i18n import t
from ui.ThemeManager import ThemeManager

class UploadCard(QWidget):
    """A file card whose background fills according to its upload progress."""

    COLORS = {
        'uploading': 'blue',
        'done': 'green',
        'error': 'red',
    }

    _RADIUS = 50

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = ''
        self._percent = 0

    def setUploadState(self, state: str, percent: int = 100):
        self._state = state
        self._percent = max(0, min(100, percent))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)

        # Keep the stylesheet background/border of .save-as-card
        opt = QStyleOption()
        opt.initFrom(self)
        self.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget, opt, painter, self)

        if not self._state:
            return

        clip = QPainterPath()
        radius = UploadCard._RADIUS
        clip.addRoundedRect(QRectF(self.rect()), radius, radius)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipPath(clip)
        width = self.width() * self._percent / 100
        color = QColor(ThemeManager.instance().getGeneralColorCode(self.COLORS[self._state]))
        color.setAlpha(80)
        painter.fillRect(QRectF(0, 0, width, self.height()), color)

UploadBatch = list[tuple[str, str]]

class DialogUpload(QDialog):
    """Prompt for one or more save-on-server filenames, validated against a list
    of names already in use and against preceding entries in the dialog.

    Upload emits `uploadRequest`; the caller performs the upload and reports back
    through the `setUploadProgress` and `setUploadFinished` slots.
    The dialog accepts itself once every file has uploaded successfully."""

    uploadRequest = pyqtSignal(list)            # list[tuple[localPath, saveName]]
    uploadProgress = pyqtSignal(str, int)       # saveName, percent
    uploadFinished = pyqtSignal(str, str)       # saveName, error ('' = success)
    sentToBackground = pyqtSignal()             # hidden while uploads are still running

    COMPACT_FROM = 2                    # number of files that shrinks the drop area

    def __init__(self, parent, localPaths: list[str] | str = [], invalidNames: list[str] = [],
                 title: str = "Save file as", extensions: list[str] = []):
        """
        Args:
            localPaths: Initial local file paths (or a single one). May be empty.
            invalidNames: Names rejected as already in use on the server.
            title: Dialog window title.
            extensions: Accepted file extensions for added files.
        """
        super().__init__(parent)
        self.setWindowTitle(t(title))
        self.setWindowFlags(
            self.windowFlags()
            & ~Qt.WindowType.WindowMaximizeButtonHint
            & ~Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setMinimumWidth(800)

        if isinstance(localPaths, str):
            localPaths = [localPaths]
        self._localPaths: list[str] = []
        self._invalidList = set(invalidNames)
        self._cards: list[UploadCard] = []
        self._boxesSavename: list[ValidatedLineEdit] = []
        self._checkboxes: list[QCheckBox] = []
        self._statuses: list[QLabel] = []
        self._errRows: list[QWidget] = []
        self._errLabels: list[QLabel] = []
        self._saveNames: list[str | None] = []
        self._uploadsInProgress: dict[str, int] = {}              # map saveName to index
        self._errors: list[str] = []

        self.uploadProgress.connect(self.setUploadProgress)
        self.uploadFinished.connect(self.setUploadFinished)

        lyt = QVBoxLayout(self)

        self._dropArea = DragAndDrop(extensions=extensions, showHint=False)
        self._dropArea.filesSelected.connect(self.addFiles)
        lyt.addWidget(self._dropArea)

        self.btnFinish = QPushButton(t('Upload'))
        self.btnCancel = QPushButton(t('Cancel'))
        self.btnErrors = QPushButton()
        self.btnCopyErrors = QPushButton(t('Copy errors'))

        self.btnFinish.setProperty('iconName', 'check')
        self.btnCancel.setProperty('iconName', 'cancel')
        self.btnErrors.setProperty('iconName', 'circle-exclamation')
        self.btnCopyErrors.setProperty('iconName', 'copy')

        self.btnFinish.setProperty('class', 'primary')
        self.btnCancel.setProperty('class', 'danger')
        self.btnErrors.setCheckable(True)
        self.btnErrors.hide()
        self.btnCopyErrors.hide()

        def copyErrors():
            QApplication.clipboard().setText('\n\n'.join(self._errors))
            ThemeManager.instance().setWidgetIcon(self.btnCopyErrors, 'check')
            QTimer.singleShot(1000, lambda: ThemeManager.instance().setWidgetIcon(self.btnCopyErrors, 'copy'))


        self.btnCancel.clicked.connect(self.reject)
        self.btnFinish.clicked.connect(self.collectData)
        self.btnErrors.toggled.connect(self._toggleErrors)
        self.btnCopyErrors.clicked.connect(copyErrors)

        lytBtns = QHBoxLayout()
        lytBtns.addStretch()
        lytBtns.setContentsMargins(8, 8, 8, 8)
        lytBtns.addWidget(self.btnFinish, stretch=0)
        lytBtns.addWidget(self.btnCopyErrors, stretch=0)
        lytBtns.addWidget(self.btnErrors, stretch=0)
        lytBtns.addWidget(self.btnCancel, stretch=0)

        self._scroll = QScrollArea()
        self._scroll.setMinimumHeight(130)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.formLyt = QFormLayout(container)
        self.formLyt.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.formLyt.setVerticalSpacing(12)
        self._scroll.setWidget(container)

        container.setProperty('transparent', True)
        self.formLyt.setProperty('transparent', True)
        self._scroll.setProperty('transparent', True)

        self._sndSuccess = QSoundEffect(self)
        self._sndSuccess.setSource(QUrl.fromLocalFile(':/sounds/success.wav'))
        self._sndSuccess.setVolume(0.4)
        
        self._sndError = QSoundEffect(self)
        self._sndError.setSource(QUrl.fromLocalFile(':/sounds/error.wav'))
        self._sndError.setVolume(0.4)

        lyt.addWidget(self._scroll, stretch=1000)
        lyt.addLayout(lytBtns)

        self.addFiles(localPaths)
        self.setMinimumHeight(600)
        self.adjustSize()

    @pyqtSlot(list)
    def addFiles(self, paths: list[str]):
        """Append a card per file, skipping files already listed."""
        key = lambda p: os.path.normcase(os.path.abspath(p))
        listed = {key(p) for p in self._localPaths}
        for path in paths:
            if key(path) not in listed:
                listed.add(key(path))
                self._addRow(path)
        self._updateDropArea()
        self._updateBtnFinishState()

    def _updateDropArea(self):
        """Full drop area while there are few files, compact afterwards."""
        count = len(self._localPaths)
        self._dropArea.setCompact(count >= self.COMPACT_FROM)
        self._scroll.setVisible(count > 0)

    def _addRow(self, path: str):
        idx = len(self._localPaths)
        localName = os.path.basename(path)
        minWidth = (self.parent().width() // 3) if self.parent() else 300

        card = UploadCard()
        cardLyt = QHBoxLayout(card)
        cardFormLyt = QFormLayout()

        cardLyt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cardFormLyt.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        cardFormLyt.setSpacing(4)

        lblLocalFileName = QLineEdit(text=localName)
        lblLocalFileName.setReadOnly(True)

        chk = QCheckBox()
        chk.setChecked(True)
        chk.setToolTip('Include/Discard File')
        chk.setCursor(Qt.CursorShape.PointingHandCursor)
        chk.toggled.connect(lambda checked, i=idx: self._onToggled(i, checked))

        box = ValidatedLineEdit(validatorFn=lambda name, i=idx: self._errInName(name, i))
        box.setMinimumWidth(minWidth)
        box.validityChanged.connect(self._updateBtnFinishState)
        box.editingFinished.connect(lambda i=idx: self._revalidateFollowing(i))

        card.setProperty('class', 'save-as-card')
        chk.setProperty('class', 'save-as-card-check')
        lblLocalFileName.setProperty('class', 'save-as-card-top')
        box.setProperty('class', 'save-as-card-bottom')

        cardFormLyt.addRow(t("Local Filename:"), lblLocalFileName)
        cardFormLyt.addRow(t("Save on Server as:"), box)

        cardLyt.addWidget(chk)
        cardLyt.addWidget(FilePreview(path, thumbSize=96))
        cardLyt.addLayout(cardFormLyt, stretch=1)
        self.formLyt.addRow(card)

        errRow = QWidget()
        errRow.hide()

        errRowLyt = QHBoxLayout(errRow)
        errRowLyt.setContentsMargins(0, 0, 0, 0)
        errRowLyt.setSpacing(8)
        errRowLyt.setAlignment(Qt.AlignmentFlag.AlignTop)

        lblError = QLabel()
        lblError.setTextFormat(Qt.TextFormat.PlainText)
        lblError.setWordWrap(True)
        lblError.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        errRowLyt.addWidget(lblError, 1)  # Stretch factor 1 pushes the copy button to the right

        btnCopy = QToolButton()
        btnCopy.setProperty('iconName', 'copy')
        btnCopy.setCursor(Qt.CursorShape.PointingHandCursor)
        btnCopy.setToolTip("Copy error message")
        btnCopy.setAutoRaise(True)

        def copyErr():
            QApplication.clipboard().setText(lblError.text())
            ThemeManager.instance().setWidgetIcon(btnCopy, 'check')
            QTimer.singleShot(1000, lambda: ThemeManager.instance().setWidgetIcon(btnCopy, 'copy'))

        btnCopy.clicked.connect(copyErr)
        errRowLyt.addWidget(btnCopy, 0, Qt.AlignmentFlag.AlignTop)

        self.formLyt.addRow(errRow)
        self._errRows.append(errRow)
        self._errLabels.append(lblError)

        self._localPaths.append(path)
        self._cards.append(card)
        self._boxesSavename.append(box)
        self._checkboxes.append(chk)
        self._statuses.append(cardFormLyt.labelForField(box))

        box.setText(localName)
        box.triggerValidate()

    def _errInName(self, name: str, index: int) -> str:
        """Check that `name` is non-empty, not in `invalidList`, and not used by any included row
        before `index` and doesn't contain special characters. Skipped rows are never invalid."""
        if index >= len(self._checkboxes) or not self._checkboxes[index].isChecked():
            return ''
        name = name.strip()
        errs = []
        prevNames = {self._boxesSavename[j].text().strip() for j in range(index) if self._checkboxes[j].isChecked()}
        specialChars = '/\\\'",'
        if not name:
            errs.append('Empty name')
        if name and name in self._invalidList:
            errs.append('A file with same name exists')
        if name and name in prevNames:
            errs.append('filename used above')
        if any(c in name for c in specialChars):
            errs.append('special characters not allowed')
        return ' • '.join(errs)

    def _onToggled(self, index: int, checked: bool):
        """Enable/disable a row and revalidate it and the rows below."""
        self._boxesSavename[index].setEnabled(checked)
        self._boxesSavename[index].triggerValidate()
        self._revalidateFollowing(index)
        self._updateBtnFinishState()

    def _revalidateFollowing(self, changedIdx: int):
        """Re-trigger validation on rows below `changed_index` when an earlier name changes."""
        for j in range(changedIdx + 1, len(self._boxesSavename)):
            self._boxesSavename[j].triggerValidate()

    def _updateBtnFinishState(self, _: bool = True):
        """Enable Finish only when there is something to upload and every name is valid."""
        self.btnFinish.setEnabled(
            any(chk.isChecked() for chk in self._checkboxes) and 
            all(box.isValid() for box in self._boxesSavename)
        )

    def collectData(self):
        """Store the trimmed filenames in `self.saveNames` (None for skipped files),
        lock the dialog and request the upload."""
        self._saveNames = [
            box.text().strip() if chk.isChecked() else None
            for box, chk in zip(self._boxesSavename, self._checkboxes)
        ]
        self._uploadRows = [i for i, name in enumerate(self._saveNames) if name]
        self._uploadsInProgress = {name: i for i, name in enumerate(self._saveNames) if name}
        self._errors.clear()
        self._lock()
        self.btnCancel.setText(t('Hide'))
        ThemeManager.instance().setWidgetIcon(self.btnCancel, 'eye-slash')
        self.btnCancel.setToolTip(t('Continue uploading in background'))
        self.btnErrors.hide()
        self.btnFinish.hide()
        self.btnFinish.clicked.disconnect()
        self.btnFinish.clicked.connect(self.accept)

        for row in self._uploadRows:
            self._setRowState(row, 'uploading', 0, '0%')
            self._cards[row].setToolTip('')

        self.uploadRequest.emit([(self._localPaths[i], self._saveNames[i]) for i in self._uploadRows])

    @property
    def pendingNames(self) -> set[str]:
        return set(self._uploadsInProgress)

    @pyqtSlot(str, int)
    def setUploadProgress(self, saveName: str, percent: int):
        row = self._uploadsInProgress.get(saveName)
        if row is not None:
            self._setRowState(row, 'uploading', percent, f'{percent}%')

    @pyqtSlot(str, str)
    def setUploadFinished(self, saveName: str, error: str = ''):
        """Report the end of one file's upload; an empty `error` means success."""
        row = self._uploadsInProgress.pop(saveName, None)
        if row is None:
            return

        if error:
            self._setRowState(row, 'error', 100, t('Failed'))
            self._cards[row].setToolTip(error)
            self._errors.append(f'{saveName}: {error}')
            self._errLabels[row].setText(error)
            self._toggleErrors(self.btnErrors.isChecked())
            self.btnErrors.show()
        else:
            self._setRowState(row, 'done', 100, t('Uploaded'))

        if not self._uploadsInProgress:
            self._onUploadBatchDone()

    def _onUploadBatchDone(self):
        if self._errors:
            self._sndError.play()
        else:
            self._sndSuccess.play()
        self.btnFinish.setText(t('Finish'))
        self.btnCancel.setText(t('Close'))
        ThemeManager.instance().setWidgetIcon(self.btnCancel, 'cancel')
        self.btnCancel.setToolTip('')
        if not self.isVisible():            # if was in background: bring it back
            self.show()
            self.raise_()

    def _setRowState(self, row: int, state: str, percent: int, text: str):
        self._cards[row].setUploadState(state, percent)
        label = self._statuses[row]
        label.setMinimumWidth(label.width())    # avoid the fields shifting
        label.setText(text)

    def _lock(self):
        self._dropArea.setVisible(False)
        for i, (chk, box) in enumerate(zip(self._checkboxes, self._boxesSavename)):
            chk.setEnabled(False)
            box.setEnabled(False)
            self.btnFinish.setEnabled(False)

    def reject(self):
        """While uploading, only hide: uploads and progress tracking continue."""
        if self._uploadsInProgress:
            self.hide()
            self.sentToBackground.emit()
        else:
            super().reject()

    def _toggleErrors(self, show: bool):
        for row, lbl in zip(self._errRows, self._errLabels):
            row.setVisible(show and bool(lbl.text()))
        self.btnCopyErrors.setVisible(show)
        label = t('Hide errors') if show else t('Show errors')
        self.btnErrors.setText(f'{label} ({len(self._errors)})')
