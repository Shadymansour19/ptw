"""Three-step password reset: username, emailed code, new password; then a success check."""
from PyQt6.QtCore import Qt, pyqtSignal, pyqtProperty, QTimer, QPointF, QVariantAnimation
from PyQt6.QtGui import QPainter, QPainterPath, QPen, QColor
from PyQt6.QtWidgets import QWidget, QLineEdit, QStackedWidget, QVBoxLayout

from ui.widgets.OtpInput import OtpInput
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


USERNAME, CODE, PASSWORD, DONE = range(4)
RESEND_SECONDS = 60


class CheckMark(QWidget):
    """A green check that draws itself."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(100)
        self._t = 0.0
        self._color = QColor("#22c55e")
        self.setProperty('class', 'check-mark')
        self.setProperty('transparent', True)
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(600)
        self._anim.valueChanged.connect(self._step)

    @pyqtProperty(QColor)
    def checkColor(self) -> QColor:
        return self._color

    @checkColor.setter
    def checkColor(self, color: QColor):
        self._color = color
        self.update()

    def _step(self, value):
        self._t = value
        self.update()

    def play(self):
        self._anim.start()

    def paintEvent(self, event):
        path = QPainterPath()
        cx, cy = self.width() / 2, self.height() / 2
        path.moveTo(cx - 34, cy)
        path.lineTo(cx - 10, cy + 24)
        path.lineTo(cx + 36, cy - 26)
        partial = QPainterPath(path.pointAtPercent(0))
        for i in range(1, int(self._t * 50) + 1):
            partial.lineTo(QPointF(path.pointAtPercent(i / 50)))
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(self._color)
        for width, alpha in ((18, 50), (7, 255)):
            color.setAlpha(alpha)
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(partial)


class ForgotPasswordPage(QWidget):
    codeRequested = pyqtSignal(str)                 # username
    codeSubmitted = pyqtSignal(str, str)            # username, code
    passwordSubmitted = pyqtSignal(str, str, str)   # username, new password, reset token
    backRequested = pyqtSignal()                    # leave for the login page

    def __init__(self, parent=None):
        super().__init__(parent)
        self.generation = 0   # changes on navigation, so late server replies can be ignored
        self._token = ''
        self._seconds = 0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        self.setProperty('transparent', True)
        self.steps = QStackedWidget()
        self.steps.setProperty('transparent', True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.steps)
        for build in (self._usernameStep, self._codeStep, self._passwordStep, self._doneStep):
            self.steps.addWidget(build())

    # ---- steps ----
    def _newStep(self, title, hint):
        page = QWidget()
        layout = _formLayout(page, title)
        layout.addWidget(_label(hint, wrap=True))
        return page, layout

    def _finishStep(self, layout, errorLabel, backText, back):
        layout.addWidget(errorLabel)
        layout.addWidget(_linkButton(backText, back), 0, Qt.AlignmentFlag.AlignRight)

    def _usernameStep(self):
        page, layout = self._newStep(t("Reset Password"), t("Enter your username to receive a code."))
        self.boxUsername = QLineEdit()
        self.boxUsername.setPlaceholderText(t("Enter username"))
        self.boxUsername.returnPressed.connect(self._requestCode)
        self.errUsername = _label('', 'login-error', wrap=True)
        layout.addWidget(self.boxUsername)
        self._finishStep(layout, self.errUsername, t("Back to Login"), self.backRequested.emit)
        layout.addWidget(_primaryButton(t("Send Code"), self._requestCode))
        layout.addStretch()
        return page

    def _codeStep(self):
        page, layout = self._newStep(t("Check your email"),
                                     t("If the account exists, a 6-digit code was sent to its email."))
        self.otp = OtpInput()
        self.otp.completed.connect(self._submitCode)
        self.errCode = _label('', 'login-error', wrap=True)
        self.btnResend = _linkButton(t("Resend Code"), self._requestCode)
        layout.addWidget(self.otp, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.errCode)
        layout.addWidget(self.btnResend, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(_linkButton(t("Back"), self.goBack), 0, Qt.AlignmentFlag.AlignRight)
        layout.addStretch()
        return page

    def _passwordStep(self):
        page, layout = self._newStep(t("New Password"), t("Choose a new password."))
        self.boxNewPassword = PasswordLineEdit()
        self.boxNewPassword.setPlaceholderText(t("Enter a new password"))
        self.boxConfirm = PasswordLineEdit()
        self.boxConfirm.setPlaceholderText(t("Repeat your new password"))
        for box in (self.boxNewPassword, self.boxConfirm):
            box.returnPressed.connect(self._submitPassword)
            layout.addWidget(box)
        self.errPassword = _label('', 'login-error', wrap=True)
        self._finishStep(layout, self.errPassword, t("Back to Login"), self.backRequested.emit)
        layout.addWidget(_primaryButton(t("Reset Password"), self._submitPassword))
        layout.addStretch()
        return page

    def _doneStep(self):
        page, layout = self._newStep(t("Password changed"), t("You can now log in with your new password."))
        self.check = CheckMark()
        layout.addWidget(self.check)
        layout.addStretch()
        return page

    # ---- actions ----
    def _username(self):
        return self.boxUsername.text().strip()

    def _requestCode(self):
        if not self._username():
            self.errUsername.setText(t("Please enter your username."))
            return
        self.errUsername.clear()
        self.errCode.clear()
        self.codeRequested.emit(self._username())

    def _submitCode(self, code):
        self.errCode.clear()
        self.codeSubmitted.emit(self._username(), code)

    def _submitPassword(self):
        password = self.boxNewPassword.getPassword()
        if not password:
            self.errPassword.setText(t("Please enter a new password."))
        elif password != self.boxConfirm.getPassword():
            self.errPassword.setText(t("Passwords do not match."))
        else:
            self.errPassword.clear()
            self.passwordSubmitted.emit(self._username(), password, self._token)

    def _tick(self):
        self._seconds -= 1
        self.btnResend.setEnabled(self._seconds <= 0)
        self.btnResend.setText(f"{t('Resend Code')} ({self._seconds})" if self._seconds > 0 else t("Resend Code"))
        if self._seconds <= 0:
            self._timer.stop()

    def _show(self, step):
        self.steps.setCurrentIndex(step)
        self.focusCurrent()
        QTimer.singleShot(0, self.focusCurrent)

    def focusCurrent(self):
        """Put the cursor in the first field of the current step."""
        focus = {USERNAME: self.boxUsername, CODE: self.otp,
                 PASSWORD: self.boxNewPassword}.get(self.steps.currentIndex())
        if focus:
            focus.setFocus(Qt.FocusReason.OtherFocusReason)

    def goBack(self):
        """Code step returns to the username step; anything else leaves for login."""
        if self.steps.currentIndex() == CODE:
            self.generation += 1
            self._show(USERNAME)
        elif self.steps.currentIndex() != DONE:
            self.backRequested.emit()

    def reset(self):
        self.generation += 1
        self._token = ''
        self._timer.stop()
        self.btnResend.setText(t("Resend Code"))
        self.btnResend.setEnabled(True)
        self.boxUsername.clear()
        self.otp.clear()
        self.boxNewPassword.setRetrievedPassword('')
        self.boxConfirm.setRetrievedPassword('')
        for err in (self.errUsername, self.errCode, self.errPassword):
            err.clear()
        self._show(USERNAME)

    # ---- results from the controller ----
    def codeSent(self):
        self.otp.clear()
        self._seconds = RESEND_SECONDS + 1
        self._tick()
        self._timer.start()
        self._show(CODE)

    def codeRequestFailed(self, message):
        (self.errCode if self.steps.currentIndex() == CODE else self.errUsername).setText(message)

    def codeVerified(self, token):
        self._token = token
        self.otp.showSuccess()
        generation = self.generation

        def advance():
            if generation == self.generation:
                self._show(PASSWORD)
        QTimer.singleShot(600, advance)

    def codeRejected(self, message):
        self.errCode.setText(message)
        self.otp.showError()
        self.otp.setFocus()

    def passwordFailed(self, message):
        self.errPassword.setText(message)

    def passwordChanged(self):
        self._token = ''
        self._show(DONE)
        self.check.play()
        generation = self.generation

        def leave():
            if generation == self.generation:
                self.backRequested.emit()
        QTimer.singleShot(2000, leave)

