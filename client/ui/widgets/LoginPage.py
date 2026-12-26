"""Normal login form."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QPushButton, QCheckBox, QHBoxLayout

from ui.widgets.SearchableComboBox import SearchableComboBox
from ui.widgets.PasswordLineEdit import PasswordLineEdit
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


class LoginPage(QWidget):
    loginRequested = pyqtSignal(str, str, bool)   # username, password, remember
    usernameSelected = pyqtSignal(str)
    forgotRequested = pyqtSignal()
    guestRequested = pyqtSignal()
    cancelRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = _formLayout(self, t("&Login").replace("&", ""))
        
        self.boxUsername = SearchableComboBox()
        self.boxUsername.setPlaceholderText(t("Enter username"))
        self.boxPassword = PasswordLineEdit()
        self.boxPassword.setPlaceholderText(t("Enter password"))
        self.btnRememberMe = QCheckBox(t('Remember me'))
        self.btnRememberMe.setChecked(True)

        self.btnLogin = _primaryButton(t("&Login"), self.submit)
        self.btnLogin.setProperty('iconName', 'login')
        btnCancel = QPushButton(t("&Cancel"))
        btnCancel.setProperty('iconName', 'cancel')
        btnGuest = QPushButton(t("Login as a &Guest"))
        btnGuest.setProperty('iconName', 'user')
        btnCancel.clicked.connect(lambda _: self.cancelRequested.emit())
        btnGuest.clicked.connect(lambda _: self.guestRequested.emit())

        self.boxUsername.lineEdit().returnPressed.connect(self.submit)
        self.boxUsername.itemSelected.connect(self.usernameSelected)
        self.boxPassword.returnPressed.connect(self.submit)

        layout.addWidget(_label(t("Username")))
        layout.addWidget(self.boxUsername)
        layout.addWidget(_label(t("Password")))
        layout.addWidget(self.boxPassword)
        layout.addWidget(_linkButton(t("Forgot Password?"), self.forgotRequested.emit), 0,
                         Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.btnRememberMe)
        layout.addWidget(self.btnLogin)
        row = QHBoxLayout()
        row.addWidget(btnCancel)
        row.addWidget(btnGuest)
        layout.addLayout(row)
        layout.addStretch()

    def submit(self):
        self.loginRequested.emit(self.boxUsername.currentText(), self.boxPassword.getPassword(),
                                 self.btnRememberMe.isChecked())

    def setRememberedUsers(self, usernames):
        self.boxUsername.setItems(usernames)
        self.boxPassword.setRetrievedPassword('')

    def setPassword(self, password):
        self.boxPassword.setRetrievedPassword(password)