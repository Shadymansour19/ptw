import os
import shutil

from PyQt6.QtCore import Qt, QPointF, QSize, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence, QPainter, QIntValidator
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtPdfWidgets import QPdfView
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QLabel, QMessageBox,
                             QToolBar, QVBoxLayout, QLineEdit)
from reports.ReportHelpers import ReportHelpers


class DialogPdfPreview(QDialog):
    def __init__(self, pdf_path, job=None, parent=None, title='PDF Preview'):
        super().__init__(parent)

        self.pdf_path = os.path.abspath(pdf_path)
        self.job = job
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(int(screen.width() * 0.8), int(screen.height() * 0.85))

        self.document = QPdfDocument(self)
        if not os.path.isfile(self.pdf_path):
            QMessageBox.warning(self, 'PDF Preview', f'PDF file not found:\n{self.pdf_path}')
            QTimer.singleShot(0, self.reject)
            return

        self.document.load(self.pdf_path)
        if self.document.status() != QPdfDocument.Status.Ready:
            QMessageBox.warning(self, 'PDF Preview', f'Could not load PDF:\n{self.pdf_path}')
            QTimer.singleShot(0, self.reject)
            return

        self.preview = QPdfView(self)
        self.preview.setDocument(self.document)
        self.preview.setPageMode(QPdfView.PageMode.MultiPage)
        self.preview.pageNavigator().currentPageChanged.connect(self._sync)

        topBar = QToolBar(self)
        topBar.setProperty('class', 'top-bar')
        topBar.setMovable(False)
        topBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)

        def addAction(slot, iconName=None, shortcut=None, group=None, checked=None, tip=None):
            a = QAction(self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
                tip = (tip + f' [{shortcut}]').strip()
            if tip:
                a.setToolTip(tip)
            if group is not None:
                a.setCheckable(True)
                group.addAction(a)
            if checked:
                a.setChecked(True)

            a.triggered.connect(slot)
            topBar.addAction(a)
            btn = topBar.widgetForAction(a)
            btn.setProperty('class', 'top-bar')
            if iconName:
                btn.setProperty('iconName', iconName)
                a.changed.connect(lambda b=btn: (b.style().unpolish(b), b.style().polish(b)))
            return a

        addAction(tip='Print', slot=self._print, iconName='print', shortcut='Ctrl+P')
        addAction(tip='Save as PDF', slot=self._savePdf, iconName='floppy-disk', shortcut='Ctrl+S')
        addAction(slot=self._openExternal, iconName='external-link', shortcut='Ctrl+O', tip='Open in external PDF viewer')
        topBar.addSeparator()

        addAction(tip='Zoom Out', slot=self._zoomOut, iconName='zoom-out', shortcut='Ctrl+-')
        self.zoomLabel = QLabel('100%')
        self.zoomLabel.setMinimumWidth(52)
        self.zoomLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        topBar.addWidget(self.zoomLabel)
        addAction(tip='Zoom In', slot=self._zoomIn, iconName='zoom-in', shortcut='Ctrl++')
        addAction(tip='Fit Width', slot=self._fitWidth, iconName='fit-width')
        addAction(tip='Fit Page', slot=self._fitPage, iconName='fit-page')
        topBar.addSeparator()

        addAction(slot=lambda: self._goto(self._currentPage() - 1), iconName='arrow-left', tip='Prev Page', shortcut='PgUp')
        self.pageEdit = QLineEdit('1')
        self.pageEdit.setFixedWidth(48)
        self.pageEdit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pageEdit.setValidator(QIntValidator(1, 9999, self))
        self.pageEdit.returnPressed.connect(lambda: self._goto(int(self.pageEdit.text() or 1)))
        topBar.addWidget(self.pageEdit)
        self.pageLabel = QLabel(' of 1 ')
        topBar.addWidget(self.pageLabel)
        addAction(slot=lambda: self._goto(self._currentPage() + 1), iconName='arrow-right', tip='Next Page', shortcut='PgDown')
        topBar.addSeparator()

        g = QActionGroup(self)
        addAction(tip='Single Page', slot=lambda: self.preview.setPageMode(QPdfView.PageMode.SinglePage), iconName='page-single', group=g, checked=True)
        addAction(tip='All Pages', slot=lambda: self.preview.setPageMode(QPdfView.PageMode.MultiPage), iconName='page-all', group=g)

        lyt = QVBoxLayout(self)
        lyt.setContentsMargins(0, 0, 0, 0)
        lyt.setSpacing(0)
        lyt.addWidget(topBar)
        lyt.addWidget(self.preview, 1)

        QTimer.singleShot(0, self._fitWidth)
        self._sync()

    def _currentPage(self):
        return self.preview.pageNavigator().currentPage() + 1

    def _sync(self, *args):
        n = max(self.document.pageCount(), 1)
        self.pageEdit.setText(str(self._currentPage()))
        self.pageLabel.setText(f' of {n} ')
        self.zoomLabel.setText(f'{round(self.preview.zoomFactor() * 100)}%')

    def _goto(self, page):
        page = min(max(page, 1), max(self.document.pageCount(), 1))
        self.preview.pageNavigator().jump(page - 1, QPointF(0, 0), self.preview.zoomFactor())
        self._sync()

    def _zoomIn(self):
        self.preview.setZoomMode(QPdfView.ZoomMode.Custom)
        self.preview.setZoomFactor(self.preview.zoomFactor() * 1.2)
        self._sync()

    def _zoomOut(self):
        self.preview.setZoomMode(QPdfView.ZoomMode.Custom)
        self.preview.setZoomFactor(self.preview.zoomFactor() / 1.2)
        self._sync()

    def _fitWidth(self):
        self.preview.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self._sync()

    def _fitPage(self):
        self.preview.setZoomMode(QPdfView.ZoomMode.FitInView)
        self._sync()

    def _print(self):
        if self.job:
            self.job.printOut(self)

    def _openExternal(self):
        try:
            ReportHelpers.openPDF(self.pdf_path, inApp=False)
        except Exception as e:
            QMessageBox.warning(self, 'Open in App', f'Could not open the file:\n{e}')

    def _savePdf(self):
        defaultName = self.job.filePrefix.rstrip('-') if self.job is not None else os.path.splitext(os.path.basename(self.pdf_path))[0]
        path, _ = QFileDialog.getSaveFileName(self, 'Save PDF', f'{defaultName}.pdf', 'PDF (*.pdf)')
        if not path:
            return
        try:
            shutil.copy2(self.pdf_path, path)
        except Exception as e:
            QMessageBox.warning(self, 'Save PDF', f'Could not save the file:\n{e}')
