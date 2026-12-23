import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QShortcut, QKeySequence, QCursor
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QDialogButtonBox, QLabel, QScrollArea, QWidget, 
    QVBoxLayout, QFrame, QPushButton, QHBoxLayout, QCheckBox, QLineEdit, QApplication
)
from ui.widgets.ValidatedLineEdit import ValidatedLineEdit
from ui.widgets.FilePreview import FilePreview
from helper.i18n import t


class DialogSaveAs(QDialog):
    """Prompt for one or more save-on-server filenames, validated against a list
    of names already in use and against preceding entries in the dialog."""

    def __init__(self, parent, localPaths: list[str] | str = [], invalidNames: list[str] = [], title: str = "Save file as"):
        """Build filename fields pre-filled with `localNames`, and Ok/Cancel buttons.

        Args:
            localPaths: A list of local file paths (or a single one).
                        Full paths are needed for content previews.
            invalidNames: Names rejected as already in use on the server.
            title: Dialog window title.
        """
        super().__init__(parent)
        self.setWindowTitle(t(title))
        self.setWindowFlags(
            self.windowFlags()
            & ~Qt.WindowType.WindowMaximizeButtonHint
            & ~Qt.WindowType.WindowMinimizeButtonHint
        )

        if isinstance(localPaths, str):
            localPaths = [localPaths]
        self.localPaths = localPaths
        self.invalidList = set(invalidNames)
        self.boxes: list[ValidatedLineEdit] = []
        self.checks: list[QCheckBox] = []
        self.saveNames: list[str | None] = []

        lyt = QVBoxLayout(self)

        self.btnFinish = QPushButton(t('Finish'))
        self.btnCancel = QPushButton(t('Cancel'))
        
        self.btnFinish.setProperty('iconName', 'check')
        self.btnCancel.setProperty('iconName', 'cancel')

        self.btnFinish.setProperty('class', 'primary')
        self.btnCancel.setProperty('class', 'danger')

        self.btnCancel.clicked.connect(self.reject)
        self.btnFinish.clicked.connect(self.collectData)

        lytBtns = QHBoxLayout()
        lytBtns.setContentsMargins(8, 8, 8, 8)
        lytBtns.addStretch()
        lytBtns.addWidget(self.btnFinish, stretch=0)
        lytBtns.addWidget(self.btnCancel, stretch=0)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        formLyt = QFormLayout(container)
        formLyt.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        formLyt.setVerticalSpacing(12)
        scroll.setWidget(container)
        
        container.setProperty('transparent', True)
        formLyt.setProperty('transparent', True)
        scroll.setProperty('transparent', True)

        minWidth = (self.parent().width() // 3) if self.parent() else 300
        fileNames = [os.path.basename(p) for p in self.localPaths]

        for idx, (path, localName) in enumerate(zip(self.localPaths, fileNames)):
            card = QWidget()
            cardLyt = QHBoxLayout(card) 
            cardFormLyt = QFormLayout()
            card.setLayout(cardLyt)

            cardLyt.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cardFormLyt.setFormAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            cardFormLyt.setSpacing(4)

            lblLocalFileName = QLineEdit(text=localName)
            lblLocalFileName.setReadOnly(True)

            chk = QCheckBox()
            chk.setChecked(True)
            chk.setToolTip('Include/Discard File')
            chk.toggled.connect(lambda checked, i=idx: self._onToggled(i, checked))
            self.checks.append(chk)

            box = ValidatedLineEdit(validatorFn=lambda name, i=idx: self._errInName(name, i))
            box.setMinimumWidth(minWidth)
            box.validityChanged.connect(self._updateBtnFinishState)
            box.editingFinished.connect(lambda i=idx: self._revalidateFollowing(i))

            self.boxes.append(box)

            card.setProperty('class', 'save-as-card')
            chk.setProperty('class', 'save-as-card-check')
            lblLocalFileName.setProperty('class', 'save-as-card-top')
            box.setProperty('class', 'save-as-card-bottom')

            cardFormLyt.addRow(t("Local Filename:"), lblLocalFileName)
            cardFormLyt.addRow(t("Save on Server as:"), box)

            cardLyt.addWidget(chk)
            cardLyt.addWidget(FilePreview(path, thumbSize=96))
            cardLyt.addLayout(cardFormLyt, stretch=1)
            formLyt.addRow(card)

        for box, localName in zip(self.boxes, fileNames):
            box.setText(localName)

        lyt.addWidget(scroll)
        lyt.addLayout(lytBtns)
        self.adjustSize()
        self._updateBtnFinishState()

        QShortcut(QKeySequence("F12"), self, activated=self._inspect)

    def _inspect(self):
        w = QApplication.widgetAt(QCursor.pos())
        while w:
            print(type(w).__name__, w.objectName(), w.property("class"),
                w.geometry(), w.graphicsEffect())
            w = w.parentWidget()

    def _errInName(self, name: str, index: int) -> str:
        """Check that `name` is non-empty, not in `invalidList`, and not used by any included row
        before `index` and doesn't contain special characters. Skipped rows are never invalid."""
        if not self.checks[index].isChecked():
            return ''
        name = name.strip()
        errs = []
        prevNames = {self.boxes[j].text().strip() for j in range(index) if self.checks[j].isChecked()}
        specialChars = '/\\\'"'
        if not name:
            errs.append('Empty name') 
        if name and name in self.invalidList:
            errs.append('A file with same name exists') 
        if name and name in prevNames:
            errs.append('filename used above') 
        if any(c in name for c in specialChars):
            errs.append('special characters not allowed') 
        return ' • '.join(errs)
    
    def _isNameValid(self, name: str, index: int) -> bool:
        return not self._errInName(name, index)

    def _onToggled(self, index: int, checked: bool):
        """Enable/disable a row and revalidate it and the rows below."""
        self.boxes[index].setEnabled(checked)
        self.boxes[index].triggerValidate()
        self._revalidateFollowing(index)
        self._updateBtnFinishState()

    def _revalidateFollowing(self, changedIdx: int):
        """Re-trigger validation on rows below `changed_index` when an earlier name changes."""
        for j in range(changedIdx + 1, len(self.boxes)):
            box = self.boxes[j]
            box.triggerValidate()

    def _updateBtnFinishState(self, _: bool = True):
        """Enable OK only when every filename field is valid."""
        self.btnFinish.setEnabled(all(box.isValid() for box in self.boxes))

    def collectData(self):
        """Store the trimmed filenames in `self.saveNames` (None for skipped files)
        and accept the dialog."""
        self.saveNames = [
            box.text().strip() if chk.isChecked() else None
            for box, chk in zip(self.boxes, self.checks)
        ]
        self.accept()
