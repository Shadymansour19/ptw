"""Login window: the sliding card, artwork, credit and navigation between the form pages.
UI only: LoginController connects to its pages' signals.
"""

import math

from PyQt6.QtCore import (Qt, pyqtSignal, pyqtProperty, QRectF, QVariantAnimation, QEasingCurve, QUrl,
                          QSize, QPointF)
from PyQt6.QtGui import (QPainter, QPainterPath, QColor, QPixmap, QFontMetrics,
                         QFontDatabase, QLinearGradient, QPen, QBrush, QDesktopServices)
from PyQt6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout, QStackedWidget,
                             QGraphicsOpacityEffect, QMessageBox, QPushButton, QMainWindow,
                             QSizePolicy, QApplication, QGridLayout)

from ui.widgets.RefreshOverlay import RefreshOverlay
from ui.widgets.LoginPage import LoginPage
from ui.widgets.ForgotPasswordPage import ForgotPasswordPage
from ui.widgets.GuestPage import GuestPage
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


def _colorProperty(attr):
    def setter(self, color):
        setattr(self, attr, QColor(color))
        self.update()
    return pyqtProperty(QColor, lambda self: getattr(self, attr), setter)


class GradientName(QLabel):
    """Developer name with a gradient; font and colors can be set in QSS."""

    startColor = _colorProperty('_startColor')
    endColor = _colorProperty('_endColor')

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        QFontDatabase.addApplicationFont(':/fonts/KaushanScript-Regular.ttf')
        self.setProperty('class', 'gradient-name')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setContentsMargins(6, 2, 6, 2)
        self._startColor = QColor("#22c55e")
        self._endColor = QColor("#3b82f6")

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
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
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

    cardColor = _colorProperty('_cardColor')
    waveColor = _colorProperty('_waveColor')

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
        self.stack.setProperty('transparent', True)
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


class LoginWindow(QMainWindow):
    """Main login window."""

    refreshRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy = False
        self.setWindowTitle(t("PTW Login"))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.CustomizeWindowHint)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowMaximizeButtonHint)

        background = QWidget()
        background.setProperty('class', 'login-background')
        background.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.card = SlidingCard(background)
        grid = QGridLayout(background)   # keeps the card centred if the window is resized
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(self.card, 0, 0, Qt.AlignmentFlag.AlignCenter)
        self._buildArt()

        self.loginPage = LoginPage()
        self.forgotPage = ForgotPasswordPage()
        self.guestPage = GuestPage()
        for page in (self.loginPage, self.forgotPage, self.guestPage):   # stack order 0, 1, 2
            self.card.stack.addWidget(page)

        self.loginPage.forgotRequested.connect(self.showForgot)
        self.loginPage.guestRequested.connect(self.showGuest)
        self.loginPage.cancelRequested.connect(self.close)
        self.forgotPage.backRequested.connect(self.showLogin)
        self.guestPage.backRequested.connect(self.showLogin)

        self.setCentralWidget(background)
        self.resize(WINDOW_W, WINDOW_H)
        frame = self.frameGeometry()
        frame.moveCenter(self.screen().availableGeometry().center())
        self.move(frame.topLeft())
        self._refreshOverlay = RefreshOverlay(self)
        # A field can't take focus while hidden or covered, so focus again afterwards.
        self._refreshOverlay.hidden.connect(self._focusSidePage)
        self.card._anim.finished.connect(self._focusSidePage)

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

    # ---- navigation ----
    def showLogin(self):
        self.card.slideTo(0)
        self.loginPage.boxUsername.setFocus()

    def showForgot(self):
        self.forgotPage.reset()
        self.card.slideTo(1, sideIndex=1)

    def showGuest(self):
        self.guestPage.reset()
        self.card.slideTo(1, sideIndex=2)

    def _focusSidePage(self):
        if not self.card.target:
            self.loginPage.boxUsername.setFocus()
        elif self.card.sideIndex == 1:
            self.forgotPage.focusCurrent()
        else:
            self.guestPage.boxName.setFocus()

    def keyPressEvent(self, event):
        """Escape steps back from a side page, and closes the app from login."""
        if event.key() != Qt.Key.Key_Escape:
            super().keyPressEvent(event)
        elif self._busy:
            return
        elif not self.card.target:
            self.close()
        elif self.card.sideIndex == 1:
            self.forgotPage.goBack()
        else:
            self.showLogin()

    # ---- called by the controller ----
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

    def reset(self):
        """Back to the just-opened state, e.g. after a logout."""
        self.forgotPage.reset()
        self.card.snapTo(0)
        self.refreshRequested.emit()
        self.loginPage.boxUsername.setFocus()

    def refresh_all_styles(self):
        for widget in self.findChildren(QWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def closeEvent(self, event):
        """No tray before login, so closing quits the application."""
        event.accept()
        QApplication.instance().quit()

