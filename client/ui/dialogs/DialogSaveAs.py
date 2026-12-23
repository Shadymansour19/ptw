from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QDialogButtonBox, QLabel, QScrollArea, QWidget, 
    QVBoxLayout, QFrame, QPushButton, QHBoxLayout
)
from ui.widgets.ValidatedLineEdit import ValidatedLineEdit
from helper.i18n import t


class DialogSaveAs(QDialog):
    """Prompt for one or more save-on-server filenames, validated against a list
    of names already in use and against preceding entries in the dialog."""

    def __init__(self, parent, localNames: list[str] | str = None, invalidList: list[str] = [], title: str = "Save file as"):
        """Build filename fields pre-filled with `localNames`, and Ok/Cancel buttons.

        Args:
            localNames: A list of local filenames (or a single filename string).
            invalidList: Names rejected as already in use on the server.
            title: Dialog window title.
        """
        super().__init__(parent)
        self.setWindowTitle(t(title))
        self.setWindowFlags(
            self.windowFlags()
            & ~Qt.WindowType.WindowMaximizeButtonHint
            & ~Qt.WindowType.WindowMinimizeButtonHint
        )

        self.localNames = localNames
        self.invalidList = set(invalidList)
        self.boxes: list[ValidatedLineEdit] = []
        self.saveNames: list[str] = []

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

        for idx, localName in enumerate(self.localNames):
            card = QWidget()
            card.setProperty('class', 'card')
            cardLyt = QFormLayout(card) 
            card.setLayout(cardLyt)

            lblLocalFileName = QLabel(text=localName)

            box = ValidatedLineEdit(validatorFn=lambda name, i=idx: self._errInName(name, i))
            box.setMinimumWidth(minWidth)
            box.validityChanged.connect(self._updateBtnFinishState)
            box.editingFinished.connect(lambda i=idx: self._revalidateFollowing(i))

            self.boxes.append(box)

            cardLyt.addRow(t("Local Filename:"), lblLocalFileName)
            cardLyt.addRow(t("Save on Server as:"), box)
            formLyt.addRow(card)

        for box, localName in zip(self.boxes, self.localNames):
            box.setText(localName)

        lyt.addWidget(scroll)
        lyt.addLayout(lytBtns)
        self._updateBtnFinishState()

    def _errInName(self, name: str, index: int) -> str:
        """Check that `name` is non-empty, not in `invalidList`, and not used by any row before `index` 
        and doesn't contain special characters."""
        name = name.strip()
        errs = []
        prevNames = {self.boxes[j].text().strip() for j in range(index)}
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

    def _revalidateFollowing(self, changedIdx: int):
        """Re-trigger validation on rows below `changed_index` when an earlier name changes."""
        for j in range(changedIdx + 1, len(self.boxes)):
            box = self.boxes[j]
            box.triggerValidate()

    def _updateBtnFinishState(self, _: bool = True):
        """Enable OK only when every filename field is valid."""
        self.btnFinish.setEnabled(all(box.isValid() for box in self.boxes))

    def collectData(self):
        """Store the trimmed filenames in `self.saveNames` and accept the dialog."""
        self.saveNames = [box.text().strip() for box in self.boxes]
        self.accept()
