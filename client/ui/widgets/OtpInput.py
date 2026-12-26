"""Six animated code boxes with a progress line, error shake and success color."""
import math

from PyQt6.QtCore import Qt, pyqtSignal, pyqtProperty, QRectF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QKeySequence
from PyQt6.QtWidgets import QWidget, QApplication

LENGTH, BOX_W, BOX_H, GAP, MARGIN = 6, 40, 52, 8, 8


DEFAULTS = {'accentColor': '#6fb1e4', 'errorColor': '#ed5c5c', 'successColor': '#22c55e',
            'borderColor': '#6c8298', 'boxColor': '#0b2238', 'textColor': '#ffffff'}


def _alpha(color, alpha):
    color = QColor(color)
    color.setAlpha(alpha)
    return color


def _colorProperty(name):
    def setter(self, color):
        self._colors[name] = QColor(color)
        self.update()
    return pyqtProperty(QColor, lambda self: self._colors[name], setter)


class OtpInput(QWidget):
    completed = pyqtSignal(str)
    accentColor = _colorProperty('accentColor')
    errorColor = _colorProperty('errorColor')
    successColor = _colorProperty('successColor')
    borderColor = _colorProperty('borderColor')
    boxColor = _colorProperty('boxColor')
    textColor = _colorProperty('textColor')

    def __init__(self, parent=None):
        super().__init__(parent)
        self._colors = {k: QColor(v) for k, v in DEFAULTS.items()}
        self.setProperty('class', 'otp-input')
        self.setProperty('transparent', True)
        self.setFixedSize(2 * MARGIN + LENGTH * BOX_W + (LENGTH - 1) * GAP, BOX_H + 2 * MARGIN + 14)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self._code, self._state = '', ''          # state: '', 'error' or 'success'
        self._pop = self._progress = 1.0
        self._shake = 0.0
        self._progress = 0.0
        self._popAnim = self._animation(180, '_pop')
        self._progressAnim = self._animation(220, '_progress')
        self._shakeAnim = self._animation(450, '_shake')

    def _animation(self, duration, attr):
        anim = QVariantAnimation(self)
        anim.setDuration(duration)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def apply(value):
            setattr(self, attr, value)
            self.update()
        anim.valueChanged.connect(apply)
        return anim

    def _run(self, anim, start, end):
        anim.stop()
        anim.setStartValue(float(start))
        anim.setEndValue(float(end))
        anim.start()

    def _setCode(self, code):
        grew = len(code) > len(self._code)
        self._code, self._state = code, ''
        self._run(self._progressAnim, self._progress, len(code) / LENGTH)
        if grew:
            self._run(self._popAnim, 0, 1)
        self.update()

    def clear(self):
        self._setCode('')

    def showError(self):
        self._state = 'error'
        self._run(self._shakeAnim, 1, 0)

    def showSuccess(self):
        self._state = 'success'
        self.update()

    def _add(self, text):
        digits = ''.join(c for c in text if c in '0123456789')
        if not digits:
            return
        base = '' if self._state == 'error' else self._code   # typing after an error starts over
        if len(base) >= LENGTH:
            return
        self._setCode((base + digits)[:LENGTH])
        if len(self._code) == LENGTH:
            self.completed.emit(self._code)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Paste):
            self._add(QApplication.clipboard().text())
        elif event.key() == Qt.Key.Key_Backspace:
            self._setCode(self._code[:-1])
        elif event.text() and event.text() in '0123456789':
            self._add(event.text())
        else:
            super().keyPressEvent(event)   # lets Escape reach the window

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(6 * self._shake * math.sin(self._shake * 8 * math.pi), 0)

        font = QFont(self.font())
        font.setPixelSize(22)
        font.setBold(True)
        accent = self._colors[{'error': 'errorColor', 'success': 'successColor'}.get(self._state, 'accentColor')]

        for i in range(LENGTH):
            box = QRectF(MARGIN + i * (BOX_W + GAP), MARGIN, BOX_W, BOX_H)
            active = self.hasFocus() and not self._state and i == len(self._code)
            lit = active or bool(self._state)
            if lit:   # soft glow: wider, fainter outlines
                for width, alpha in ((9, 25), (6, 45), (4, 70)):
                    painter.setPen(QPen(_alpha(accent, alpha), width))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(box, 12, 12)
            painter.setPen(QPen(accent if lit else self._colors['borderColor'], 1.5))
            painter.setBrush(self._colors['boxColor'])
            painter.drawRoundedRect(box, 12, 12)

            if i < len(self._code):
                scale = 0.5 + 0.5 * self._pop if i == len(self._code) - 1 else 1.0
                painter.save()
                painter.translate(box.center())
                painter.scale(scale, scale)
                painter.setFont(font)
                painter.setPen(self._colors['textColor'])
                painter.drawText(QRectF(-BOX_W / 2, -BOX_H / 2, BOX_W, BOX_H),
                                 Qt.AlignmentFlag.AlignCenter, self._code[i])
                painter.restore()

        y = MARGIN + BOX_H + 14
        width = self.width() - 2 * MARGIN
        painter.setPen(QPen(_alpha(self._colors['borderColor'], 110), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(MARGIN, y, MARGIN + width, y)
        if self._progress > 0:
            painter.setPen(QPen(accent, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(MARGIN, y, MARGIN + int(width * self._progress), y)