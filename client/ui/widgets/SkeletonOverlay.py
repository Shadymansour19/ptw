from PyQt6.QtCore import Qt, QTimer, QEvent, QPoint, QRect
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QBrush
from PyQt6.QtWidgets import (QWidget, QLabel, QLineEdit, QPushButton, QComboBox, 
                             QTextEdit, QPlainTextEdit, QAbstractItemView, QTableView, QHeaderView)


class SkeletonOverlay(QWidget):
    TARGETS = set([QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QAbstractItemView])

    def __init__(self, host: QWidget, targets=set(), extraTargets=set()):
        super().__init__(host)
        self.host = host
        if targets:
            self.targets = tuple(targets)
        else:
            self.targets = tuple(self.TARGETS | extraTargets)
        self._targetObjects: set[QWidget] = set()
        self.phase = 0.0
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self._tick)
        host.installEventFilter(self)
        self.hide()

    def start(self, targetObjects: list[QWidget] = []):
        self.setGeometry(self.host.rect())
        self._targetObjects = set(targetObjects)
        self.raise_()
        self.show()
        self.timer.start()

    def stop(self):
        self._targetObjects.clear()
        self.timer.stop()
        self.hide()

    def eventFilter(self, obj, ev):
        if obj is self.host and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show) and self.isVisible():
            self.setGeometry(self.host.rect())
            self.raise_()
        return False

    def _tick(self):
        self.phase = (self.phase + 0.01) % 1.0
        self.update()

    def _paintTextEdit(self, p, r: QRect):
        padX, padY = 12, 12
        lineH, gap = 14, 8
        availW = r.width() - padX * 2
        if availW <= 10:
            return
        ratios = (0.96, 0.82, 0.91, 0.68, 0.88, 0.66, 0.73, 0.45)
        y = r.y() + padY
        row = 0
        while y + lineH <= r.bottom() - padY:
            w = int(availW * ratios[row % len(ratios)])
            if w > 10:
                p.drawRoundedRect(QRect(r.x() + padX, y, w, lineH), 5, 5)
            y += lineH + gap
            row += 1
    
    def _paintTable(self, p, tbl: QTableView):
        vp = tbl.viewport()
        o = vp.mapTo(self.host, QPoint(0, 0))
        hdr = tbl.horizontalHeader()
        rowH, row, y = 34, 0, 0
        while y + rowH <= vp.height():
            for col in range(tbl.model().columnCount()):
                if hdr.isSectionHidden(col):
                    continue
                x = hdr.sectionViewportPosition(col)
                w = hdr.sectionSize(col) - 20
                w = int(w * (0.5 + 0.5 * (((row * 7 + col * 3) % 5) / 4)))
                if w > 10:
                    p.drawRoundedRect(QRect(o.x() + x + 10, o.y() + y + 10, w, 14), 6, 6)
            y += rowH
            row += 1

    def _isTarget(self, c):
        return (
            c in self._targetObjects if self._targetObjects else
            isinstance(c, self.targets) or c.property("skeleton") is True
        )

    def _insideCovered(self, w):
        p = w.parentWidget()
        while p is not None and p is not self.host:
            if (isinstance(p, QAbstractItemView) or p in self._targetObjects or p.property("skeleton") is True):
                return True
            p = p.parentWidget()
        return False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = self.host.palette().window().color()
        dark = bg.lightness() < 128
        base = QColor(60, 60, 60) if dark else QColor(225, 225, 225)
        hi = QColor(85, 85, 85) if dark else QColor(245, 245, 245)

        w = self.width()
        x = self.phase * w * 2 - w * 0.5

        g = QLinearGradient(x, 0, x + w * 0.65, 0)
        g.setColorAt(0.0, base)
        g.setColorAt(0.35, base)
        g.setColorAt(0.5, hi)
        g.setColorAt(0.65, base)
        g.setColorAt(1.0, base)
        
        shimmer = QBrush(g)
        cover = QBrush(bg)
        p.setPen(Qt.PenStyle.NoPen)

        for c in self.host.findChildren(QWidget):
            if (c is self or not c.isVisible() or isinstance(c, QHeaderView)
                    or c.property("skeletonSkip") is True
                    or not self._isTarget(c) or self._insideCovered(c)):
                continue

            if hasattr(c, "skeletonPath"):
                o = c.mapTo(self.host, QPoint(0, 0))
                path = c.skeletonPath().translated(o.x(), o.y())
                p.setBrush(shimmer)
                p.drawPath(path)
            elif isinstance(c, (QPlainTextEdit, QTextEdit)):
                r = QRect(c.mapTo(self.host, QPoint(0, 0)), c.size())
                p.setBrush(cover)
                p.drawRect(r)
                p.setBrush(shimmer)
                self._paintTextEdit(p, r)
                continue
            elif isinstance(c, QTableView):
                vp = c.viewport()
                r = QRect(vp.mapTo(self.host, QPoint(0, 0)), vp.size())
                p.setBrush(cover)
                p.drawRect(r)
                p.setBrush(shimmer)
                self._paintTable(p, c)
            else:
                r = QRect(c.mapTo(self.host, QPoint(0, 0)), c.size())
                p.setBrush(cover)
                p.drawRect(r)
                p.setBrush(shimmer)
                p.drawRoundedRect(r, 6, 6)