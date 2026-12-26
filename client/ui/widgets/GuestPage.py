"""Guest login form."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QLineEdit, QMessageBox

from ui.widgets.SearchableComboBox import SearchableComboBox
from PyQt6.QtWidgets import QLabel, QPushButton, QSizePolicy, QVBoxLayout
from helper.i18n import t


def _label(text, cssClass='transparent', textSize=None, wrap=False):
    lbl = QLabel(text)
    lbl.setProperty('class', cssClass)
    if textSize:
        lbl.setProperty('textSize', textSize)
    lbl.setWordWrap(wrap)
    return lbl


def _linkButton(text, slot):
    btn = QPushButton(text)
    btn.setProperty('class', 'hyperlink')
    btn.setProperty('transparent', True)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    btn.clicked.connect(lambda _: slot())
    return btn


def _primaryButton(text, slot):
    btn = QPushButton(text)
    btn.setProperty('class', 'primary')
    btn.clicked.connect(lambda _: slot())
    return btn


def _formLayout(page, title):
    page.setProperty('transparent', True)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(10)
    layout.addStretch()
    layout.addWidget(_label(title, textSize='extra-large', wrap=True))
    return layout


class GuestPage(QWidget):
    submitted = pyqtSignal(str, str)   # name, department
    backRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._departments = []
        layout = _formLayout(self, t("Continue as Guest"))
        self.boxName = QLineEdit()
        self.boxName.setPlaceholderText(t("Enter your full name"))
        self.boxName.returnPressed.connect(self.submit)
        self.boxDepartment = SearchableComboBox()

        layout.addWidget(_label(t("Name")))
        layout.addWidget(self.boxName)
        layout.addWidget(_label(t("Department")))
        layout.addWidget(self.boxDepartment)
        layout.addWidget(_linkButton(t("Back to Login"), self.backRequested.emit), 0,
                         Qt.AlignmentFlag.AlignRight)
        layout.addWidget(_primaryButton(t("Continue"), self.submit))
        layout.addStretch()

    def setDepartments(self, departments):
        self._departments = [str(d) for d in departments]

    def reset(self):
        self.boxName.clear()
        self.boxDepartment.setItems(self._departments)
        self.boxName.setFocus()

    def submit(self):
        name = self.boxName.text().strip()
        if not name:
            QMessageBox.warning(self, t("Error"), t("Please enter your name."))
            return
        self.submitted.emit(name, self.boxDepartment.currentText())