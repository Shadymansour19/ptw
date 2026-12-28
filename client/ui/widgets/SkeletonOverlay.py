from functools import partial

from PyQt6.QtCore import Qt, QTimer, QEvent, QPoint, QRect, QVariantAnimation, pyqtProperty
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QBrush
from PyQt6.QtWidgets import (QWidget, QLineEdit, QComboBox, QTextEdit, QPlainTextEdit,
                             QAbstractItemView, QTableView, QHeaderView)
from ui.ThemeManager import ThemeManager


class _Band:
    """One independently revealed slice of the skeleton (table row, text line, or whole widget)."""
    __slots__ = ("top", "draw", "step")

    def __init__(self, top, draw):
        self.top = top
        self.draw = draw      # draw(p, cover, shimmer)
        self.step = 0


class SkeletonOverlay(QWidget):
    TARGETS = set([QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QAbstractItemView])
    FALLBACK_ROW_H = 34
    STEP_BUCKET = 8          # tops within this many px reveal together

    def _colorProp(attr):
        def get(self):
            return getattr(self, attr, None) or QColor()
        def set_(self, color):
            setattr(self, attr, color)
            self.update()
        return pyqtProperty(QColor, get, set_)

    baseColor = _colorProp("_base")
    hiColor = _colorProp("_hi")
    coverColor = _colorProp("_cover")

    def __init__(self, host: QWidget, targets=set(), extraTargets=set()):
        super().__init__(host)
        self._host = host
        if targets:
            self._targets = tuple(targets)
        else:
            self._targets = tuple(self.TARGETS | set(extraTargets))
        self._targetObjects: set[QWidget] = set()
        self._revealing = False
        self._revealAnim = None
        self._bands: list[_Band] = []
        self._elapsed = 0.0
        self._per = 0.0
        self._fade = 120.0
        self.phase = 0.0
        self._base = self._hi = self._cover = None
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self._tick)
        host.installEventFilter(self)
        self.hide()

    def start(self, targetObjects: list[QWidget] = []):
        self._finish()
        self.setGeometry(self._host.rect())
        self._targetObjects = set(targetObjects)
        self.raise_()
        self.show()
        self.timer.start()

    def stop(self, total=1200, maxPerStep=50, fade=200):
        """Stop skeleton & reveal content row-by-row."""
        if not self.isVisible() or self._revealing:
            return
        bands = self._buildBands()
        if not bands:
            self._finish()
            return

        keys = sorted({b.top // self.STEP_BUCKET for b in bands})
        index = {k: i for i, k in enumerate(keys)}
        for b in bands:
            b.step = index[b.top // self.STEP_BUCKET]

        n = len(keys)
        self._per = min(float(maxPerStep), total / n)
        self._fade = float(fade)
        duration = int((n - 1) * self._per + self._fade)

        self._bands = bands
        self._elapsed = 0.0
        self._revealing = True
        self._revealAnim = QVariantAnimation(self, startValue=0.0, endValue=float(duration), duration=duration)
        self._revealAnim.valueChanged.connect(self._onReveal)
        self._revealAnim.finished.connect(self._finish)
        self._revealAnim.start()

    def _onReveal(self, v):
        self._elapsed = float(v)
        self.update()

    def _finish(self):
        if self._revealAnim:
            self._revealAnim.stop()
            self._revealAnim = None
        self._revealing = False
        self._bands = []
        self._elapsed = 0.0
        self._targetObjects.clear()
        self.timer.stop()
        self.hide()

    def eventFilter(self, obj, ev):
        if obj is self._host and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show) and self.isVisible():
            self.setGeometry(self._host.rect())
            self.raise_()
        return False

    def _tick(self):
        self.phase = (self.phase + 0.01) % 1.0
        self.update()

    # ---------- targets ----------

    def _isTarget(self, c):
        return (
            c in self._targetObjects if self._targetObjects else
            isinstance(c, self._targets) or c.property("skeleton") is True
        )

    def _insideCovered(self, w):
        p = w.parentWidget()
        while p is not None and p is not self._host:
            if (isinstance(p, QAbstractItemView) or p in self._targetObjects or p.property("skeleton") is True):
                return True
            p = p.parentWidget()
        return False

    def _paintedTargets(self):
        return [c for c in self._host.findChildren(QWidget)
                if not (c is self or not c.isVisible() or isinstance(c, QHeaderView)
                        or c.property("skeletonSkip") is True
                        or not self._isTarget(c) or self._insideCovered(c))]

    def _buildBands(self) -> list[_Band]:
        bands = []
        for c in self._paintedTargets():
            o = c.mapTo(self._host, QPoint(0, 0))
            if hasattr(c, "skeletonPath"):
                path = c.skeletonPath().translated(o.x(), o.y())
                bands.append(_Band(o.y(), partial(self._drawPath, path)))
            elif isinstance(c, (QPlainTextEdit, QTextEdit)):
                bands += self._textBands(c, QRect(o, c.size()))
            elif isinstance(c, QTableView):
                bands += self._tableBands(c)
            else:
                r = QRect(o, c.size())
                bands.append(_Band(r.top(), partial(self._drawBox, r)))
        return bands

    def _textBands(self, c, r: QRect) -> list[_Band]:
        padX = 12
        availW = r.width() - padX * 2
        fm = c.fontMetrics()
        lineH = max(10, fm.ascent())
        step = max(20, fm.lineSpacing() + 8)
        ratios = (0.96, 0.82, 0.91, 0.68, 0.88, 0.66, 0.73, 0.45)

        # real content height in px
        doc = c.document()
        size = doc.documentLayout().documentSize().height()
        if isinstance(c, QPlainTextEdit):
            size *= fm.lineSpacing()          # plain text edit reports height in lines
        realH = int(size) if doc.characterCount() > 1 else 0
        realSteps = max(1, -(-realH // step))  # ceil, at least 1 step

        bands, y, row = [], 0, 0
        while y < r.height():
            h = min(step, r.height() - y)
            top = r.y() + y
            band = QRect(r.x(), top, r.width(), h)
            bars = []
            if h == step and availW > 10:
                w = int(availW * ratios[row % len(ratios)])
                if w > 10:
                    bars.append(QRect(r.x() + padX, top + (step - lineH) // 2, w, lineH))
            # bands past the real content share the last real line's step
            stepTop = r.y() + min(row, realSteps - 1) * step
            bands.append(_Band(stepTop, partial(self._drawRow, band, bars)))
            y += step
            row += 1
        return bands

    def _tableBands(self, tbl: QTableView) -> list[_Band]:
        vp = tbl.viewport()
        o = vp.mapTo(self._host, QPoint(0, 0))
        hdr = tbl.horizontalHeader()
        model = tbl.model()
        cols = model.columnCount() if model else 0
        rows = model.rowCount() if model else 0
        vh = vp.height()

        # (y, h) in viewport coords: real visible rows first, then fixed-height filler
        spans = []
        y = 0
        for r in range(rows):
            if tbl.isRowHidden(r):
                continue
            ry, rh = tbl.rowViewportPosition(r), tbl.rowHeight(r)
            if ry + rh <= 0:
                continue
            if ry >= vh:
                break
            spans.append((ry, rh, True))
            y = ry + rh
        while y < vh:
            spans.append((y, self.FALLBACK_ROW_H, False))
            y += self.FALLBACK_ROW_H

        bands = []
        lastRealTop = None
        for i, (ry, rh, real) in enumerate(spans):
            top, bottom = max(ry, 0), min(ry + rh, vh)
            if bottom <= top:
                continue
            band = QRect(o.x(), o.y() + top, vp.width(), bottom - top)
            bars = []
            if ry >= 0 and ry + rh <= vh:
                barH = 14
                for col in range(cols):
                    if hdr.isSectionHidden(col):
                        continue
                    x = hdr.sectionViewportPosition(col)
                    w = hdr.sectionSize(col) - 20
                    w = int(w * (0.5 + 0.5 * (((i * 7 + col * 3) % 5) / 4)))
                    if w > 10:
                        bars.append(QRect(o.x() + x + 10, o.y() + ry + (rh - barH) // 2, w, barH))
            absTop = o.y() + top
            if real:
                lastRealTop = absTop
            # filler shares the last real row's step (or its own if the table is empty)
            stepTop = lastRealTop if (not real and lastRealTop is not None) else absTop
            b = _Band(stepTop, partial(self._drawRow, band, bars))
            bands.append(b)
        return bands

    @staticmethod
    def _drawPath(path, p, cover, shimmer):
        p.setBrush(shimmer)
        p.drawPath(path)

    @staticmethod
    def _drawBox(r, p, cover, shimmer):
        p.setBrush(cover)
        p.drawRect(r)
        p.setBrush(shimmer)
        p.drawRoundedRect(r, 6, 6)

    @staticmethod
    def _drawRow(band, bars, p, cover, shimmer):
        p.setBrush(cover)
        p.drawRect(band)
        p.setBrush(shimmer)
        for b in bars:
            p.drawRoundedRect(b, 6, 6)

    def _bandOpacity(self, band: _Band) -> float:
        t = (self._elapsed - band.step * self._per) / self._fade
        return 1.0 - max(0.0, min(1.0, t))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = self._cover or self._host.palette().window().color()
        dark = (ThemeManager.instance().resolve_current_theme() == ThemeManager.Types.DARK)
        base = self._base or QColor("#3c3c3c" if dark else "#e1e1e1")
        hi = self._hi or QColor("#555555" if dark else "#f5f5f5")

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

        if self._revealing:
            for b in self._bands:
                op = self._bandOpacity(b)
                if op <= 0:
                    continue
                p.setOpacity(op)
                b.draw(p, cover, shimmer)
            p.setOpacity(1.0)
        else:
            for b in self._buildBands():
                b.draw(p, cover, shimmer)