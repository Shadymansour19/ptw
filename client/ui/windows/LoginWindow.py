"""Login screen UI: sliding card with login, forgot password and guest entry.
UI only: it emits signals, and LoginController answers them.
Widget styling is in QSS; painted colors come from ThemeManager general colors.
"""

import math

from PyQt6.QtCore import (Qt, pyqtSignal, QRectF, QVariantAnimation, pyqtProperty,
                          QEasingCurve, QUrl, QSize, QPointF)
from PyQt6.QtGui import (QPainter, QPainterPath, QColor, QPixmap, QFontMetrics,
                         QFontDatabase, QLinearGradient, QPen, QBrush, QDesktopServices)
from PyQt6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout, QStackedWidget,
                             QGraphicsOpacityEffect, QMessageBox, QToolButton, QLineEdit,
                             QPushButton, QCheckBox, QMainWindow, QSizePolicy, QApplication)

from ui.widgets.SearchableComboBox import SearchableComboBox
from ui.widgets.RefreshOverlay import RefreshOverlay
from ui.ThemeManager import ThemeManager
from helper.i18n import t

WINDOW_W, WINDOW_H = 1080, 720
CARD_W, CARD_H = 980, 680
WAVE_SHIFT_FROM_FORM = 40
FORM_W = 360
ART_W = CARD_W - FORM_W
WAVE = 50

CONTACTS = [
    ('github', "GitHub", "https://github.com/shadymansour19"),
    ('linkedin', "LinkedIn", "https://www.linkedin.com/in/shadymansour19"),
    ('email', "Email", "mailto:shadymansour19@gmail.com"),
    ('whatsapp', "WhatsApp", "https://wa.me/201069360912"),
]


def _label(text, cssClass=None, txtSize=None, wrap=False):
    label = QLabel(text)
    if cssClass:
        label.setProperty('class', cssClass)
    if txtSize:
        label.setProperty('textSize', txtSize)
    label.setWordWrap(wrap)
    return label


from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QFontDatabase, QLinearGradient, QPainter, QPen, QFont
from PyQt6.QtWidgets import QLabel, QSizePolicy


class GradientName(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        QFontDatabase.addApplicationFont(':/fonts/KaushanScript-Regular.ttf')
        self.setProperty('class', 'gradient-name')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setContentsMargins(6, 2, 6, 2)

        self._startColor = QColor("#22c55e")
        self._endColor = QColor("#3b82f6")

    @pyqtProperty(QColor)
    def startColor(self) -> QColor:
        return self._startColor

    @startColor.setter
    def startColor(self, color: QColor):
        self._startColor = color
        self.update()

    @pyqtProperty(QColor)
    def endColor(self) -> QColor:
        return self._endColor

    @endColor.setter
    def endColor(self, color: QColor):
        self._endColor = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        gradient = QLinearGradient(QPointF(0, 0), QPointF(self.width(), 0))
        gradient.setColorAt(0, self._startColor)
        gradient.setColorAt(1, self._endColor)
        painter.setFont(self.font())
        painter.setPen(QPen(QBrush(gradient), 1))
        painter.drawText(self.contentsRect(), self.alignment(), self.text())


def _creditSection():
    section = QWidget()
    layout = QVBoxLayout(section)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)

    nameRow = QHBoxLayout()
    nameRow.addStretch()
    nameRow.addWidget(_label(t("Developed by"), 'transparent'))
    nameRow.addWidget(GradientName("Shady Mansour"))
    nameRow.addStretch()
    layout.addLayout(nameRow)

    iconRow = QHBoxLayout()
    iconRow.setSpacing(12)
    iconRow.addStretch()
    for icon, tip, url in CONTACTS:
        button = QPushButton()
        button.setProperty('iconName', icon)
        button.setProperty('class', 'contact')
        button.setIconSize(QSize(24, 24))
        button.setToolTip(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _, u=url: QDesktopServices.openUrl(QUrl(u)))
        iconRow.addWidget(button)
    iconRow.addStretch()
    layout.addLayout(iconRow)
    return section


def _pixmap(path, width, height, ratio):
    pix = QPixmap(path).scaled(int(width * ratio), int(height * ratio),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    pix.setDevicePixelRatio(ratio)
    return pix


class SlidingCard(QWidget):
    """Card with a wavy half that slides across it.
    progress 0 = art left / form right, 1 = form left / art right."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty('class', 'login-card-slide')
        self.setFixedSize(CARD_W, CARD_H)
        self.progress = 0.0
        self.target = 0.0
        self.sideIndex = 1

        self._cardColor = QColor("#12324f")
        self._waveColor = QColor("#22507b")

        self.art = QWidget(self)
        self.art.resize(ART_W, CARD_H)

        self.form = QWidget(self)
        self.form.setProperty('transparent', True)
        self.form.setProperty('class', 'login-form')
        self.form.resize(FORM_W, CARD_H)

        self.stack = QStackedWidget()
        formLayout = QVBoxLayout(self.form)
        formLayout.setContentsMargins(32, 32, 32, 32)
        formLayout.addWidget(self.stack)

        self._fade = QGraphicsOpacityEffect(self.form)
        self._fade.setEnabled(False)
        self.form.setGraphicsEffect(self._fade)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(900)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self.setProgress)

        self.setProgress(0.0)

    @pyqtProperty(QColor)
    def cardColor(self) -> QColor:
        return self._cardColor

    @cardColor.setter
    def cardColor(self, color: QColor):
        self._cardColor = color
        self.update()

    @pyqtProperty(QColor)
    def waveColor(self) -> QColor:
        return self._waveColor

    @waveColor.setter
    def waveColor(self, color: QColor):
        self._waveColor = color
        self.update()

    def slideTo(self, target: float, sideIndex: int | None = None):
        if sideIndex is not None:
            self.sideIndex = sideIndex
        self.target = float(target)
        self._anim.stop()
        self._anim.setStartValue(self.progress)
        self._anim.setEndValue(float(target))
        self._anim.start()

    def snapTo(self, target: float):
        self.target = float(target)
        self._anim.stop()
        self.setProgress(float(target))

    def _x(self, x, width):
        """Mirror a position for right-to-left layouts."""
        return CARD_W - x - width if self.isRightToLeft() else x

    def setProgress(self, p):
        self.progress = p
        self.art.move(self._x(round(p * FORM_W), ART_W), 0)
        self.form.move(self._x(round((1 - p) * ART_W), FORM_W), 0)
        self.stack.setCurrentIndex(self.sideIndex if p >= 0.5 else 0)

        opacity = abs(1 - 2 * p)
        self._fade.setEnabled(opacity < 0.999)
        self._fade.setOpacity(opacity)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 24, 24)
        painter.setClipPath(clip)
        painter.fillRect(self.rect(), self._cardColor)

        if self.isRightToLeft():
            painter.translate(CARD_W, 0)
            painter.scale(-1, 1)

        p, h = self.progress, CARD_H
        left = p * FORM_W + WAVE_SHIFT_FROM_FORM * p
        right = p * FORM_W + ART_W - WAVE_SHIFT_FROM_FORM * (1 - p)
        bulge = math.sin(math.pi * p)
        a = WAVE * max(p, bulge)          # left edge is flat at rest on the left
        b = WAVE * max(1 - p, bulge)      # right edge is flat at rest on the right

        shape = QPainterPath()
        shape.moveTo(left, 0)
        shape.lineTo(right, 0)
        shape.cubicTo(right, h * .15, right + b, h * .22, right + b, h * .40)
        shape.cubicTo(right + b, h * .62, right - b, h * .70, right - b, h)
        shape.lineTo(left, h)
        shape.cubicTo(left, h * .80, left - a, h * .72, left - a, h * .52)
        shape.cubicTo(left - a, h * .30, left + a, h * .22, left + a, 0)
        shape.closeSubpath()
        painter.fillPath(shape, self._waveColor)


class PasswordLineEdit(QLineEdit):
    """Password field with a show/hide button. A password retrieved from the keyring is
    never placed in the widget's text (only a fixed-length sentinel), so it cannot be
    revealed, copied or read by accessibility tools. Read it with getPassword()."""

    _SENTINEL = '•' * 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self._visible = False
        self._realValue = ''

        self._btn = QToolButton(self)
        self._btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setToolTip(t("Show / hide password"))
        self._btn.clicked.connect(self._toggle_visibility)
        self._btn.setFixedSize(28, 28)
        self._btn.setProperty('class', 'password-show-hide')

        self.setEchoMode(QLineEdit.EchoMode.Password)
        self._update_icon()
        self.setTextMargins(0, 0, self._btn.width() + 4, 0)
        self.textEdited.connect(self._onTextEdited)

    def _toggle_visibility(self):
        if not self._btn.isEnabled():
            return
        self._visible = not self._visible
        self.setEchoMode(QLineEdit.EchoMode.Normal if self._visible else QLineEdit.EchoMode.Password)
        self._update_icon()

    def _onTextEdited(self, text):
        # First edit over a retrieved password: drop the placeholder, keep what was typed.
        if self._realValue:
            self._realValue = ''
            self.setText(text.replace(self._SENTINEL[0], ''))
        self.setToggleEnabled(True)

    def setRetrievedPassword(self, password: str):
        self._realValue = password or ''
        self.setText(self._SENTINEL if self._realValue else '')
        self.setToggleEnabled(not self._realValue)

    def getPassword(self) -> str:
        return self._realValue or self.text()

    def setToggleEnabled(self, enabled: bool):
        self._btn.setEnabled(enabled)
        if not enabled and self._visible:
            self._visible = False
            self.setEchoMode(QLineEdit.EchoMode.Password)
            self._update_icon()

    def _update_icon(self):
        ThemeManager.instance().setWidgetIcon(self._btn, 'eye' if self._visible else 'eye-slash')
        self._btn.setIconSize(QSize(18, 18))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._btn.move(self.width() - self._btn.width() - 4, (self.height() - self._btn.height()) // 2)


class LoginWindow(QMainWindow):
    loginRequested = pyqtSignal(str, str, bool)          # username, password, remember
    usernameSelected = pyqtSignal(str)
    resetCodeRequested = pyqtSignal(str, object)         # username, callback(err)
    passwordResetRequested = pyqtSignal(str, str, str)   # username, new password, code
    guestRequested = pyqtSignal(str, str)                # name, department
    refreshRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._departments = []
        self._busy = False
        self._resetRequest = 0
        self.setWindowTitle(t("PTW Login"))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.CustomizeWindowHint)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowMaximizeButtonHint)

        background = QWidget()
        background.setProperty('class', 'login-background')
        background.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.card = SlidingCard(background)
        self.card.move((WINDOW_W - CARD_W) // 2, (WINDOW_H - CARD_H) // 2)

        self._buildArt()
        self.card.stack.addWidget(self._buildLoginPage())
        self.card.stack.addWidget(self._buildResetPage())
        self.card.stack.addWidget(self._buildGuestPage())

        self.setCentralWidget(background)
        self.card.setProgress(0.0)

        self.resize(WINDOW_W, WINDOW_H)
        frame = self.frameGeometry()
        frame.moveCenter(self.screen().availableGeometry().center())
        self.move(frame.topLeft())

        self._refreshOverlay = RefreshOverlay(self)

    def _buildArt(self):
        ratio = self.devicePixelRatioF()
        layout = QVBoxLayout(self.card.art)
        layout.setContentsMargins(44, 24, 44, 14)

        logo = QLabel()
        logo.setPixmap(_pixmap(':/logos/ptw-logo.png', 320, 160, ratio))
        caption = _label("RASHPETCO  ·  PERMIT TO WORK", cssClass='transparent', txtSize='large')
        artwork = QLabel()
        artwork.setPixmap(_pixmap(':/logos/ptw-artwork.png', 460, 320, ratio))

        for widget in (logo, caption):
            layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        layout.addWidget(artwork, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(_creditSection())

    def _newPage(self, title):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addStretch()
        layout.addWidget(_label(title, txtSize='extra-large', wrap=True))
        return page, layout

    def _linkButton(self, text, slot):
        btn = QPushButton(text)
        btn.setProperty('class', 'hyperlink')
        btn.setProperty('transparent', True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        btn.clicked.connect(slot)
        return btn

    def _primaryButton(self, text, slot, icon=None):
        btn = QPushButton(icon, text) if icon else QPushButton(text)
        btn.setProperty('class', 'primary')
        btn.clicked.connect(slot)
        return btn

    def _buildLoginPage(self):
        page, layout = self._newPage(t("&Login").replace("&", ""))

        self.boxUsername = SearchableComboBox()
        self.boxPassword = PasswordLineEdit()
        self.btnRememberMe = QCheckBox(t('Remember me'))
        self.btnForgotPassword = self._linkButton(t("Forgot Password?"), self.forgotPassword)
        self.btnCancel = QPushButton(t("&Cancel"))
        self.btnLogin = self._primaryButton(t("&Login"), self.login)
        self.btnGuest = QPushButton(t("Login as a &Guest"))

        self.btnCancel.setProperty('iconName', 'cancel')
        self.btnLogin.setProperty('iconName', 'login')
        self.btnGuest.setProperty('iconName', 'user')

        self.btnRememberMe.setChecked(True)
        self.boxUsername.setPlaceholderText(t("Enter username"))
        self.boxPassword.setPlaceholderText(t("Enter password"))

        self.boxUsername.lineEdit().returnPressed.connect(self.login)
        self.boxUsername.itemSelected.connect(self.usernameSelected)
        self.boxPassword.returnPressed.connect(self.login)
        self.btnCancel.clicked.connect(self.close)
        self.btnGuest.clicked.connect(self.loginAsGuest)

        layout.addWidget(QLabel(t("Username")))
        layout.addWidget(self.boxUsername)
        layout.addWidget(QLabel(t("Password")))
        layout.addWidget(self.boxPassword)
        layout.addWidget(self.btnForgotPassword, 0, Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.btnRememberMe)
        layout.addWidget(self.btnLogin)

        row = QHBoxLayout()
        row.addWidget(self.btnCancel)
        row.addWidget(self.btnGuest)
        layout.addLayout(row)
        layout.addStretch()
        return page

    def _buildResetPage(self):
        page, layout = self._newPage(t("Reset Password"))

        self.boxResetUsername = QLineEdit()
        self.boxResetUsername.setReadOnly(True)
        self.boxResetCode = QLineEdit()
        self.boxResetCode.setPlaceholderText(t("Enter verification code"))
        self.boxNewPassword = PasswordLineEdit()
        self.boxNewPassword.setPlaceholderText(t("Enter a new password"))
        self.boxConfirmPassword = PasswordLineEdit()
        self.boxConfirmPassword.setPlaceholderText(t("Repeat your new password"))
        self.lblResetStatus = _label("", 'login-status', wrap=True)
        self.btnResetSubmit = self._primaryButton(t("Reset Password"), self._submitReset)

        for field in (self.boxResetCode, self.boxNewPassword, self.boxConfirmPassword):
            field.returnPressed.connect(self._submitReset)

        for text, field in ((t("Username"), self.boxResetUsername),
                            (t("6-digit Code"), self.boxResetCode),
                            (t("New Password"), self.boxNewPassword),
                            (t("Confirm Password"), self.boxConfirmPassword)):
            layout.addWidget(QLabel(text))
            layout.addWidget(field)
        layout.addWidget(self.lblResetStatus)
        layout.addWidget(self._linkButton(t("Back to Login"), self._backToLogin), 0,
                         Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.btnResetSubmit)
        layout.addStretch()
        return page

    def _buildGuestPage(self):
        page, layout = self._newPage(t("Continue as Guest"))

        self.boxGuestName = QLineEdit()
        self.boxGuestName.setPlaceholderText(t("Enter your full name"))
        self.boxGuestDepartment = SearchableComboBox()
        self.boxGuestName.returnPressed.connect(self._submitGuest)

        layout.addWidget(QLabel(t("Name")))
        layout.addWidget(self.boxGuestName)
        layout.addWidget(QLabel(t("Department")))
        layout.addWidget(self.boxGuestDepartment)
        layout.addWidget(self._linkButton(t("Back to Login"), self._backToLogin), 0,
                         Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self._primaryButton(t("Continue"), self._submitGuest))
        layout.addStretch()
        return page

    def _clearResetFields(self):
        self._resetRequest += 1
        self.boxResetCode.clear()
        self.boxNewPassword.setRetrievedPassword('')
        self.boxConfirmPassword.setRetrievedPassword('')
        self.lblResetStatus.clear()

    def _backToLogin(self):
        self._clearResetFields()
        self.card.slideTo(0)

    def forgotPassword(self):
        username = self.boxUsername.currentText()
        if not username:
            QMessageBox.warning(self, t("Error"), t("Please enter your username to reset your password."))
            return

        self._clearResetFields()
        self.boxResetUsername.setText(username)
        self._setResetEnabled(False)
        self.card.slideTo(1, sideIndex=1)
        self.setBusy(True)
        request = self._resetRequest
        self.resetCodeRequested.emit(username, lambda err: self._onResetCodeResult(request, err))

    def _onResetCodeResult(self, request, err):
        self.setBusy(False)
        if request != self._resetRequest:
            return
        if err:
            QMessageBox.warning(self, t("Error"), err)
            self._backToLogin()
        else:
            self.lblResetStatus.setText(t("Verification code sent. Check your email."))
            self._setResetEnabled(True)
            self.boxResetCode.setFocus()

    def _setResetEnabled(self, enabled: bool):
        for w in (self.boxResetCode, self.boxNewPassword, self.boxConfirmPassword, self.btnResetSubmit):
            w.setEnabled(enabled)

    def _submitReset(self):
        if self._busy:
            return
        newPassword = self.boxNewPassword.getPassword()
        if not newPassword:
            QMessageBox.warning(self, t("Error"), t("Please enter a new password."))
            return
        if newPassword != self.boxConfirmPassword.getPassword():
            QMessageBox.warning(self, t("Error"), t("Passwords do not match."))
            return
        # Stay on this page until the controller reports success.
        self.passwordResetRequested.emit(self.boxResetUsername.text(), newPassword,
                                         self.boxResetCode.text())

    def passwordResetSucceeded(self):
        self._backToLogin()

    def loginAsGuest(self):
        self.boxGuestName.clear()
        self.boxGuestDepartment.setItems([str(dept) for dept in self._departments])
        self.card.slideTo(1, sideIndex=2)
        self.boxGuestName.setFocus()

    def _submitGuest(self):
        name = self.boxGuestName.text().strip()
        if not name:
            QMessageBox.warning(self, t("Error"), t("Please enter your name."))
            return
        self.card.slideTo(0)
        self.guestRequested.emit(name, self.boxGuestDepartment.currentText())

    def login(self):
        self.loginRequested.emit(self.boxUsername.currentText(), self.boxPassword.getPassword(),
                                 self.btnRememberMe.isChecked())

    # ---- called by the controller ----
    def setDepartments(self, departments):
        self._departments = departments

    def setRememberedUsers(self, usernames):
        self.boxUsername.setItems(usernames)
        self.boxPassword.setRetrievedPassword('')

    def setPassword(self, password):
        self.boxPassword.setRetrievedPassword(password)

    def setWaiting(self, waiting: bool):
        self.setCursor(Qt.CursorShape.WaitCursor if waiting else Qt.CursorShape.ArrowCursor)

    def setBusy(self, busy: bool):
        self._busy = busy
        if busy:
            self._refreshOverlay.showBusy()
        else:
            self._refreshOverlay.hideBusy()

    def showError(self, message):
        QMessageBox.warning(self, t("Error"), message)

    def showSuccess(self, message):
        QMessageBox.information(self, t("Success"), message)

    def reset(self):
        """Back to the just-opened state, e.g. after a logout."""
        self._clearResetFields()
        self.card.snapTo(0)
        self.refreshRequested.emit()
        self.boxUsername.setFocus()

    def refresh_all_styles(self):
        for widget in self.findChildren(QWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def keyPressEvent(self, event):
        """Escape returns to login from a side page, and closes the app from login."""
        if event.key() != Qt.Key.Key_Escape:
            super().keyPressEvent(event)
        elif not self._busy:
            if self.card.target:
                self._backToLogin()
            else:
                self.close()

    def closeEvent(self, event):
        """No tray before login, so closing quits the application."""
        event.accept()
        QApplication.instance().quit()
