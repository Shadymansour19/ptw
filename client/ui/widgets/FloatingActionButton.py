from math import hypot
from PyQt6.QtCore import (Qt, QEvent, QTimer, QPropertyAnimation, QEasingCurve,
                          QParallelAnimationGroup, QSequentialAnimationGroup, pyqtSignal)
from PyQt6.QtWidgets import QPushButton, QWidget, QGraphicsOpacityEffect, QApplication
from PyQt6.QtGui import QCursor


class FloatingActionButton(QPushButton):
    """Floating button. With no sub buttons it emits `triggered` on click.
    With sub buttons, a click expands/collapses them instead."""

    triggered = pyqtSignal()

    SOLID_RADIUS = 40
    FADE_RADIUS = 200
    MIN_OPACITY = 0.3
    SUB_SIZE = 44
    SUB_GAP = 12
    ANIM_MS = 180
    STAGGER_MS = 40

    def __init__(self, parent: QWidget, size=60, margin=20):
        super().__init__(parent)
        self._margin = margin
        self._subs = []            # list of (button, opacity effect)
        self._expanded = False
        self._anim = None

        self.setFixedSize(size, size)
        self.setProperty('class', 'floating')

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(self.MIN_OPACITY)
        self.setGraphicsEffect(self._effect)

        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._updateProximity)
        self._timer.start()

        parent.installEventFilter(self)
        super().clicked.connect(self._onMainClicked)
        self.reposition()

    def addSubButton(self, icon = None, text: str = "", tooltip = "", callback = None):
        btn = QPushButton(text=text, parent=self.parentWidget())
        if icon:
            btn.setIcon(icon)
        btn.setFixedHeight(self.SUB_SIZE)
        btn.setMinimumWidth(self.SUB_SIZE)
        btn.setProperty('class', 'floating-sub')
        btn.setToolTip(tooltip)
        btn.ensurePolished()
        btn.adjustSize()
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.hide()
        btn.clicked.connect(lambda: (self.collapse(), callback() if callback else None))
        self._subs.append(btn)
        return btn

    def expand(self):
        if self._expanded or not self._subs:
            return
        self._expanded = True
        self._effect.setOpacity(1.0)          # main button stays fully visible
        QApplication.instance().installEventFilter(self)
        self._animate(True)

    def collapse(self):
        if not self._expanded:
            return
        self._expanded = False
        QApplication.instance().removeEventFilter(self)
        self._animate(False)

    def reposition(self):
        p = self.parentWidget()
        self.move(p.width() - self.width() - self._margin, p.height() - self.height() - self._margin)
        if self._expanded:
            for i, btn in enumerate(self._subs):
                btn.move(self._targetPos(i))
        self.raise_()

    def _originPos(self, btn):
        from PyQt6.QtCore import QPoint
        return QPoint(self.x() + self.width() - btn.width(), self.geometry().center().y() - btn.height() // 2)

    def _targetPos(self, i):
        from PyQt6.QtCore import QPoint
        btn = self._subs[i]
        x = self.x() + self.width() - btn.width()
        y = self.y() - self.SUB_GAP - self.SUB_SIZE - i * (self.SUB_SIZE + self.SUB_GAP)
        return QPoint(x, y)

    def _animate(self, show: bool):
        if self._anim:
            self._anim.stop()
            self._anim.deleteLater()
        group = QParallelAnimationGroup(self)
        n = len(self._subs)
        for i, btn in enumerate(self._subs):
            if show and not btn.isVisible():
                btn.move(self._originPos(btn))
                btn.show()
            move = QPropertyAnimation(btn, b"pos")
            move.setDuration(self.ANIM_MS)
            move.setStartValue(btn.pos())
            move.setEndValue(self._targetPos(i) if show else self._originPos(btn))
            move.setEasingCurve(QEasingCurve.Type.OutBack if show else QEasingCurve.Type.InCubic)

            seq = QSequentialAnimationGroup()
            seq.addPause((i if show else n - 1 - i) * self.STAGGER_MS)
            seq.addAnimation(move)
            group.addAnimation(seq)

        group.finished.connect(self._onAnimFinished)
        self._anim = group
        self.raise_()
        group.start()

    def _onAnimFinished(self):
        if not self._expanded:
            for btn in self._subs:
                btn.hide()

    def _onMainClicked(self):
        if not self._subs:
            self.triggered.emit()
        elif self._expanded:
            self.collapse()
        else:
            self.expand()

    def eventFilter(self, obj, event):
        t = event.type()
        if obj is self.parentWidget() and t == QEvent.Type.Resize:
            self.reposition()
        elif self._expanded and t == QEvent.Type.MouseButtonPress:
            gp = event.globalPosition().toPoint()
            widgets = [self] + [b for b in self._subs]
            if not any(w.rect().contains(w.mapFromGlobal(gp)) for w in widgets):
                self.collapse()          # click outside closes; click still goes through
        return super().eventFilter(obj, event)

    def _updateProximity(self):
        """fade the floating action button toward `_FAB_MIN_OPACITY` 
        as the cursor moves away from it, and back to fully solid
        as the cursor comes within `_FAB_SOLID_RADIUS` - proximity rather than just
        direct hover, since QSS `:hover` alone only reacts once the cursor is already
        over the button."""
        
        if self._expanded or not self.isVisible():
            return
        
        cursor = self.mapFromGlobal(QCursor.pos())
        rect = self.rect()
        dx = max(rect.left() - cursor.x(), 0, cursor.x() - rect.right())
        dy = max(rect.top() - cursor.y(), 0, cursor.y() - rect.bottom())
        distance = (dx ** 2 + dy ** 2) ** 0.5
        if distance <= self.SOLID_RADIUS:
            opacity = 1.0
        elif distance >= self.FADE_RADIUS:
            opacity = self.MIN_OPACITY
        else:
            span = self.FADE_RADIUS - self.SOLID_RADIUS
            frac = (distance - self.SOLID_RADIUS) / span
            opacity = 1.0 - frac * (1.0 - self.MIN_OPACITY)
        self._effect.setOpacity(opacity)


        # g = self.mapFromGlobal(QCursor.pos())
        # r = self.rect()
        # dx = max(r.left() - g.x(), 0, g.x() - r.right())
        # dy = max(r.top() - g.y(), 0, g.y() - r.bottom())
        # d = hypot(dx, dy)
        # k = min(max((d - self.SOLID_RADIUS) / (self.FADE_RADIUS - self.SOLID_RADIUS), 0), 1)
        # self._effect.setOpacity(1.0 - k * (1.0 - self.MIN_OPACITY))
