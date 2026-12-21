from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence, QIntValidator
from PyQt6.QtPrintSupport import QPrintPreviewWidget
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QLabel, QMessageBox,
                             QSpinBox, QToolBar, QVBoxLayout, QLineEdit)
from ui.ThemeManager import ThemeManager
from reports.ReportHelpers import ReportHelpers


class DialogPrintPreview(QDialog):
    def __init__(self, job, printer, parent=None, title='Print Preview', theme: ThemeManager.Types = ThemeManager.Types.SYSTEM):
        super().__init__(parent)
        self.job = job
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(int(screen.width() * 0.8), int(screen.height() * 0.85))

        self.preview = QPrintPreviewWidget(printer, self)
        self.preview.paintRequested.connect(job.paint)
        self.preview.previewChanged.connect(self._sync)
        
        topBar = QToolBar(self)
        topBar.setProperty('class', 'top-bar')
        topBar.setMovable(False)
        topBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        def addAction(slot, text='', iconName=None, shortcut=None, group=None, checked=None, tip=None):
            a = QAction(self)
            if text:
                a.setText(text)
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

        addAction(tip='Zoom Out', slot=lambda: self._zoom(self.preview.zoomOut), iconName='zoom-out', shortcut='Ctrl+-')
        self.zoomLabel = QLabel('100%')
        self.zoomLabel.setMinimumWidth(52)
        self.zoomLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        topBar.addWidget(self.zoomLabel)
        addAction(tip='Zoom In', slot=lambda: self._zoom(self.preview.zoomIn), iconName='zoom-in', shortcut='Ctrl++')
        addAction(tip='Fit Width', slot=lambda: self._zoom(self.preview.fitToWidth), iconName='fit-width')
        addAction(tip='Fit Page', slot=lambda: self._zoom(self.preview.fitInView), iconName='fit-page')
        topBar.addSeparator()

        addAction(slot=lambda: self._goto(self.preview.currentPage() - 1), iconName='arrow-left', tip='Prev Page', shortcut='PgUp')
        self.pageEdit = QLineEdit('1')
        self.pageEdit.setFixedWidth(48)
        self.pageEdit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pageEdit.setValidator(QIntValidator(1, 9999, self))
        self.pageEdit.returnPressed.connect(lambda: self._goto(int(self.pageEdit.text() or 1)))
        topBar.addWidget(self.pageEdit)
        self.pageLabel = QLabel(' of 1 ')
        topBar.addWidget(self.pageLabel)
        addAction(slot=lambda: self._goto(self.preview.currentPage() + 1), iconName='arrow-right', tip='Next Page', shortcut='PgDown')
        topBar.addSeparator()

        g = QActionGroup(self)
        V = QPrintPreviewWidget.ViewMode
        addAction(tip='Single', slot=lambda: self.preview.setViewMode(V.SinglePageView), iconName='page-single', group=g, checked=True)
        addAction(tip='Facing', slot=lambda: self.preview.setViewMode(V.FacingPagesView), iconName='page-facing', group=g)
        addAction(tip='All', slot=lambda: self.preview.setViewMode(V.AllPagesView), iconName='page-all', group=g)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(topBar)
        lay.addWidget(self.preview, 1)

        QTimer.singleShot(0, lambda: self._zoom(self.preview.fitToWidth))
    
    def _sync(self):
        n = max(self.preview.pageCount(), 1)
        self.pageEdit.setText(str(self.preview.currentPage()))
        self.pageLabel.setText(f' of {n} ')
        self.zoomLabel.setText(f'{round(self.preview.zoomFactor() * 100)}%')
    
    def _zoom(self, fn):
        fn()
        self._sync()

    def _goto(self, page):
        page = min(max(page, 1), max(self.preview.pageCount(), 1))
        self.preview.setCurrentPage(page)
        self._sync()

    def _print(self):
        self.job.printOut(self)

    def _openExternal(self):
        try:
            ReportHelpers.openPDF(self.job.toTempPdf())
        except Exception as e:
            QMessageBox.warning(self, 'Open in App', f'Could not open the file:\n{e}')

    def _savePdf(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Save PDF', f'{self.job.filePrefix.rstrip("-")}.pdf',
                                              'PDF (*.pdf)')
        if not path:
            return
        try:
            self.job.toPdf(path)
        except Exception as e:
            QMessageBox.warning(self, 'Save PDF', f'Could not save the file:\n{e}')