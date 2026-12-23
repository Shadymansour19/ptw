import os
from PyQt6.QtCore import Qt, QFileInfo, pyqtSignal, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QFileDialog, QLabel, QPushButton, QVBoxLayout, QWidget
from helper.i18n import t


class DragAndDrop(QWidget):
    filesSelected = pyqtSignal(list)

    def __init__(self, parent=None, extensions: list[str] = [], singleFile: bool = False, defaultDir: str = '', showHint: bool = True):
        super().__init__(parent)

        self._extensions: tuple[str, ...] = tuple(
            ext.lower() if ext.startswith('.') else '.' + ext.lower()
            for ext in extensions
        )
        self._singleFile = singleFile
        self._defaultDir = defaultDir

        self.setAcceptDrops(True)
        self.setProperty('dragging', False)
        self.setMinimumHeight(360)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        lyt = QVBoxLayout(self)
        lyt.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icn = QPushButton()
        icn.setProperty('class', 'icon-only')
        icn.setProperty('iconName', 'upload')
        icn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        icn.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        icn.setIconSize(QSize(96, 96))

        self._idleText = 'Drag and drop a file here' if self._singleFile else 'Drag and drop files here'
        self._activeText = 'Drop file to upload' if self._singleFile else 'Drop files to upload'

        self.lblDragAndDrop = QLabel(t(self._idleText))
        lblOr = QLabel(t('or'))
        self.btnSelect = QPushButton(t('Select file') if self._singleFile else t('Select files'))

        for lbl in (icn, self.lblDragAndDrop, lblOr):
            lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.lblDragAndDrop.setMargin(20)
        self.lblDragAndDrop.setProperty('textSize', 'extra-large')
        self.lblDragAndDrop.setMinimumWidth(420)
        self.lblDragAndDrop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lblOr.setProperty('textSize', 'large')
        self.btnSelect.setProperty('textSize', 'extra-large')

        self.btnSelect.setProperty('class', 'primary')
        self.btnSelect.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnSelect.clicked.connect(self._dlgSelectFiles)

        lyt.addSpacing(20)
        lyt.addStretch()
        lyt.addWidget(icn, alignment=Qt.AlignmentFlag.AlignCenter)
        lyt.addWidget(self.lblDragAndDrop, alignment=Qt.AlignmentFlag.AlignCenter)
        lyt.addWidget(lblOr, alignment=Qt.AlignmentFlag.AlignCenter)
        lyt.addWidget(self.btnSelect, alignment=Qt.AlignmentFlag.AlignCenter)
        lyt.addStretch()

        if showHint:
            hintParts = []
            
            if self._singleFile:
                hintParts.append(t('Single file only'))
            else:
                hintParts.append(t('Multi files allowed'))

            if self._extensions:
                formatted = ', '.join(ext.lstrip('.').upper() for ext in self._extensions)
                hintParts.append(t('Accepts only') + f' ({formatted})')

            lblHint = QLabel(' • '.join(hintParts))
            lblHint.setProperty('class', 'drag-hint')
            lblHint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            lyt.addSpacing(20)
            lyt.addWidget(lblHint, alignment=Qt.AlignmentFlag.AlignCenter)

    def _isValidPath(self, path: str) -> bool:
        info = QFileInfo(path)
        if not info.isFile():
            return False
        return path.lower().endswith(self._extensions) if self._extensions else True

    def _extractValidPaths(self, urls) -> list[str]:
        valid = [
            url.toLocalFile()
            for url in urls
            if url.isLocalFile() and self._isValidPath(url.toLocalFile())
        ]
        if self._singleFile and len(valid) > 1:
            return []
        return valid

    def _buildFileFilter(self) -> str:
        if not self._extensions:
            return 'All Files (*)'
        patterns = ' '.join(f'*{ext}' for ext in self._extensions)
        return f'Supported Files ({patterns});;All Files (*)'

    def _dlgSelectFiles(self):
        fileFilter = self._buildFileFilter()
        if self._singleFile:
            path, _ = QFileDialog.getOpenFileName(self, 'Select file', self._defaultDir, fileFilter)
            paths = [path] if path else []
        else:
            paths, _ = QFileDialog.getOpenFileNames(self, 'Select files', self._defaultDir, fileFilter)

        paths = [p for p in paths if self._isValidPath(p)]
        if paths:
            self._defaultDir = os.path.dirname(paths[0])
            self.filesSelected.emit(paths)

    def _setDragging(self, state: bool):
        self.setProperty('dragging', state)
        self.lblDragAndDrop.setText(t(self._activeText) if state else t(self._idleText))
        self.btnSelect.setEnabled(not state)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and self._extractValidPaths(event.mimeData().urls()):
            self._setDragging(True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._setDragging(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self._setDragging(False)
        filePaths = self._extractValidPaths(event.mimeData().urls())
        if filePaths:
            self.filesSelected.emit(filePaths)
            event.acceptProposedAction()
        else:
            event.ignore()
