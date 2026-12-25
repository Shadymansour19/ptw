from PyQt6.QtCore import Qt, QSize, QPoint, QFileInfo, QMimeDatabase, QRect, QTimer
from PyQt6.QtGui import QPixmap, QImage, QImageReader, QPainter, QColor, QFont
from PyQt6.QtWidgets import QLabel, QFrame, QFileIconProvider, QStyle
from PyQt6.QtPdf import QPdfDocument


class FilePreview(QLabel):
    """Small thumbnail of any file; hovering shows an enlarged popup.

    Images, PDFs (first page) and text files get a real preview.
    Everything else shows the OS icon for the file type.
    """

    def __init__(self, path: str, thumbSize: int = 64, previewSize: int = 640, parent=None):
        super().__init__(parent)
        self.path = path
        self.previewSize = previewSize
        self._popup: QLabel | None = None

        self._hoverTimer = QTimer(self)
        self._hoverTimer.setSingleShot(True)
        self._hoverTimer.setInterval(1000)
        self._hoverTimer.timeout.connect(self._showPopup)

        self.setFixedSize(thumbSize, thumbSize)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        box = QSize(thumbSize, thumbSize)
        pix = self._renderContent(box)
        self._hasContent = pix is not None
        self.setPixmap(pix if pix is not None else self._renderIcon(box))

    # ---------- rendering ----------

    def _renderContent(self, box: QSize) -> QPixmap | None:
        """Return a preview of the file fitted into `box`, or None if unsupported."""
        info = QFileInfo(self.path)
        if not info.isFile():
            return None

        dpr = self.devicePixelRatioF()
        target = box * dpr

        if info.suffix().lower() == 'pdf':
            img = self._readPdf(target)
        else:
            img = self._readImage(target) or self._readText(target)

        if img is None:
            return None
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(dpr)
        return pix

    def _readImage(self, box: QSize) -> QImage | None:
        reader = QImageReader(self.path)
        reader.setAutoTransform(True)
        if not reader.canRead():
            return None
        size = reader.size()
        if size.isValid() and (size.width() > box.width() or size.height() > box.height()):
            reader.setScaledSize(size.scaled(box, Qt.AspectRatioMode.KeepAspectRatio))
        img = reader.read()
        return None if img.isNull() else img

    def _readPdf(self, box: QSize) -> QImage | None:
        if QPdfDocument is None:
            return None
        doc = QPdfDocument(None)
        doc.load(self.path)
        if doc.pageCount() < 1:
            return None
        size = doc.pagePointSize(0).scaled(box.toSizeF(), Qt.AspectRatioMode.KeepAspectRatio).toSize()
        page = doc.render(0, size)
        doc.close()
        if page.isNull():
            return None

        # PDF pages render with a transparent background
        img = QImage(page.size(), QImage.Format.Format_RGB32)
        img.fill(QColor('white'))
        painter = QPainter(img)
        painter.drawImage(0, 0, page)
        painter.end()
        return img

    def _readText(self, box: QSize) -> QImage | None:
        if not QMimeDatabase().mimeTypeForFile(self.path).inherits('text/plain'):
            return None
        try:
            with open(self.path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read(3000)
        except OSError:
            return None

        img = QImage(box, QImage.Format.Format_RGB32)
        img.fill(QColor('white'))
        painter = QPainter(img)
        font = QFont('Courier New')
        font.setPixelSize(max(4, box.height() // 36))
        painter.setFont(font)
        painter.setPen(QColor('black'))
        margin = box.width() // 20
        painter.drawText(QRect(QPoint(0, 0), box).adjusted(margin, margin, -margin, -margin),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, text)
        painter.end()
        return img

    def _renderIcon(self, box: QSize) -> QPixmap:
        icon = QFileIconProvider().icon(QFileInfo(self.path))
        if icon.isNull():
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        return icon.pixmap(box)

    # ---------- hover ----------

    def enterEvent(self, event):
        self._hoverTimer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hoverTimer.stop()
        self._hidePopup()
        super().leaveEvent(event)

    def hideEvent(self, event):
        self._hoverTimer.stop()
        self._hidePopup()
        super().hideEvent(event)

    def _showPopup(self):
        if not self._hasContent:
            return

        if self._popup is None:
            pix = self._renderContent(QSize(self.previewSize, self.previewSize))
            if pix is None:
                return
            self._popup = QLabel(self, flags=Qt.WindowType.ToolTip)
            self._popup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self._popup.setFrameShape(QFrame.Shape.Box)
            self._popup.setContentsMargins(4, 4, 4, 4)
            self._popup.setPixmap(pix)
            self._popup.adjustSize()

        # Beside the thumbnail, kept inside the screen
        screen = self.screen().availableGeometry()
        size = self._popup.size()
        pos = self.mapToGlobal(QPoint(self.width() + 8, 0))
        if pos.x() + size.width() > screen.right():
            pos.setX(self.mapToGlobal(QPoint(0, 0)).x() - size.width() - 8)
        pos.setY(max(screen.top(), min(pos.y(), screen.bottom() - size.height())))

        self._popup.move(pos)
        self._popup.show()

    def _hidePopup(self):
        if self._popup is not None:
            self._popup.hide()
