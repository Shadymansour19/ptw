from collections.abc import Callable
from PyQt6.QtCore import Qt, QPoint, QRectF, QEvent, QPropertyAnimation, pyqtSignal, pyqtProperty
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath
from PyQt6.QtWidgets import QWidget, QLineEdit, QLabel, QGraphicsOpacityEffect
from ui.ThemeManager import ThemeManager

class _FloatingErrorPopup(QLabel):
    """Rounded bubble with an arrow, drawn as a child of the top-level window."""
    ARROW = 6

    def __init__(self):
        super().__init__()
        self._bubble = QColor('#DC2626')
        self._below = False
        self._arrowX = 16
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setProperty('class', 'floating-err')
        self.setWordWrap(False)

        self._fx = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fx)
        self._fade = QPropertyAnimation(self._fx, b'opacity', self)
        self._fade.setDuration(140)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)

    def _getBubble(self):
        return self._bubble

    def _setBubble(self, color):
        self._bubble = QColor(color)
        self.update()

    bubbleColor = pyqtProperty(QColor, _getBubble, _setBubble)

    def _applyMargins(self):
        top = self.ARROW if self._below else 0
        bottom = 0 if self._below else self.ARROW
        self.setContentsMargins(10, 6 + top, 10, 6 + bottom)
        self.adjustSize()

    def place(self, target: QWidget):
        window = target.window()
        if self.parentWidget() is not window:
            self.setParent(window)
        if target.visibleRegion().isEmpty():  # scrolled out of view
            self.hide()
            return

        self.ensurePolished()
        self._below = False
        self._applyMargins()
        origin = target.mapTo(window, QPoint(0, 0))
        y = origin.y() - self.height() - 2
        if y < 0:  # no room above, flip below
            self._below = True
            self._applyMargins()
            y = origin.y() + target.height() + 2
        x = max(0, min(origin.x(), window.width() - self.width()))
        self._arrowX = max(12, min(origin.x() - x + 16, self.width() - 12))
        self.move(x, y)

        if self.isHidden():
            self._fade.start()
            self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a, w, h, x = self.ARROW, self.width(), self.height(), self._arrowX
        body = QRectF(0, a if self._below else 0, w, h - a)
        path = QPainterPath()
        path.addRoundedRect(body, 6, 6)
        arrow = QPainterPath()
        edge = body.top() + 1 if self._below else body.bottom() - 1
        tip = 0 if self._below else h
        arrow.moveTo(x - a, edge)
        arrow.lineTo(x, tip)
        arrow.lineTo(x + a, edge)
        arrow.closeSubpath()
        p.fillPath(path.united(arrow), self._bubble)
        p.end()
        super().paintEvent(event)


class ValidatedLineEdit(QLineEdit):
    """QLineEdit with live validation, QSS state styling, and floating error bubble.
    validatorFn should return error message if any, otherwise return  empty string"""

    validityChanged = pyqtSignal(bool)

    def __init__(self, validatorFn: Callable[[str], str], parent=None):
        super().__init__(parent)
        self._errorColor = QColor('#DC2626')  # overridden by QSS
        self._errAction = None
        self._hovered = False
        self.validatorFn = validatorFn
        self.errPopup = None
        self._wantPopup = False
        self.errPopup = _FloatingErrorPopup()
        self.errPopup.setText(validatorFn(self.text()))
        self.errPopup.hide()
        self.destroyed.connect(self.errPopup.deleteLater)

        self._errAction = self.addAction(QIcon(), QLineEdit.ActionPosition.TrailingPosition)
        self._errAction.setVisible(False)
        self._refreshIcon()

        self.setProperty('invalid', False)
        self.textChanged.connect(self.validateInput)

    def _refreshIcon(self):
        if not self._errAction:
            return
        pix = ThemeManager.instance().getThemedIcon('circle-exclamation').pixmap(32, 32)
        p = QPainter(pix)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(pix.rect(), self._errorColor)
        p.end()
        self._errAction.setIcon(QIcon(pix))

    def _getErrorColor(self):
        return self._errorColor

    def _setErrorColor(self, color):
        self._errorColor = QColor(color)
        self._refreshIcon()

    errorColor = pyqtProperty(QColor, _getErrorColor, _setErrorColor)

    def validateInput(self, text: str):
        err = self.validatorFn(text)
        vld = (not text) or (not err)

        self.validityChanged.emit(vld)
        self.setProperty('invalid', not vld)
        self.style().unpolish(self)
        self.style().polish(self)
        self.errPopup.setText(err)
        self._errAction.setVisible(not vld)

        if not vld and (self.hasFocus() or self._hovered):
            self._showError()
        else:
            self._hideError()

    def triggerValidate(self):
        self.validateInput(self.text())

    def _showError(self):
        if not self.errPopup:
            return
        self._wantPopup = True
        # Follow the field when it, a scroll area, or the window moves or resizes
        widget = self
        while widget:
            widget.installEventFilter(self)
            widget = None if widget.isWindow() else widget.parentWidget()
        self.errPopup.place(self)

    def _hideError(self):
        self._wantPopup = False
        if self.errPopup:
            self.errPopup.hide()

    def eventFilter(self, obj, event):
        if self._wantPopup and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self.errPopup.place(self)
        return super().eventFilter(obj, event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.property('invalid'):
            self._showError()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if not self._hovered:
            self._hideError()

    def enterEvent(self, event):  # covers the text and the error icon
        super().enterEvent(event)
        self._hovered = True
        if self.property('invalid'):
            self._showError()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hovered = False
        if not self.hasFocus():
            self._hideError()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._hovered = False
        self._hideError()

    def isValid(self) -> bool:
        return not self.validatorFn(self.text())

    def setValidatorFn(self, validatorFn: Callable[[str], str]):
        self.validatorFn = validatorFn
