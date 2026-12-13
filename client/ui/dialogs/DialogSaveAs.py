
from PyQt6.QtCore import Qt, QDir, QFileInfo
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
                              QGridLayout, QWidget, QLineEdit, QComboBox,
                              QTextEdit, QPushButton, QCheckBox, QRadioButton, QButtonGroup,
                              QDialogButtonBox, QMessageBox,
                              QFileDialog, QSizePolicy, QFrame, QLabel, QInputDialog)
from PyQt6.QtGui import QFont, QKeySequence, QShortcut, QColor

from helper.i18n import t



class DialogSaveAs(QDialog):
    """Small prompt for a save-on-server filename, validated against a list of names
    already in use (e.g. existing MIWIs or attachments)."""

    def __init__(self, parent, initName: str = '', invalidList: list[str] = [], title: str = "Save file as"):
        """Build the filename field, pre-filled with initName, and Ok/Cancel buttons.

        Args:
            invalidList: names that are rejected (Ok stays disabled) as
                already in use.
        """
        super().__init__(parent)
        self.setWindowTitle(t(title))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowMaximizeButtonHint & ~Qt.WindowType.WindowMinimizeButtonHint)
        lyt = QFormLayout()
        lyt.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.setLayout(lyt)
        self.invalidList = invalidList

        self.boxFileName = QLineEdit()
        self.boxFileName.setText(initName)
        self.boxFileName.setMinimumWidth(self.parent().width() // 3)
        self.btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.boxFileName.textChanged.connect(self.checkSaveName)

        lyt.addRow(t("Save on Server as:"), self.boxFileName)
        lyt.addRow(self.btns)

        self.btns.accepted.connect(self.collectData)
        self.btns.rejected.connect(self.reject)
        self.checkSaveName()

    def checkSaveName(self):
        """Enable Ok only for a non-empty, not-already-used name; flag the field red otherwise.

        Slot for the filename field's textChanged.
        """
        name = self.boxFileName.text().strip()
        self.btns.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(name) and name not in self.invalidList)
        self.boxFileName.setProperty('error', name in self.invalidList or not name)
        self.boxFileName.style().unpolish(self.boxFileName)
        self.boxFileName.style().polish(self.boxFileName)

    def collectData(self):
        """Store the trimmed filename as self.savename and accept the dialog.

        Slot for the Ok button (connected to btns.accepted).
        """
        self.savename = self.boxFileName.text().strip()
        self.accept()
