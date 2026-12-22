import os
import re
import shutil

from PyQt6.QtCore import Qt, QPointF, QRectF, QSize, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QShortcut, QKeySequence, QIntValidator, QPainter, QPageLayout, QPageSize
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtPdfWidgets import QPdfView
from PyQt6.QtPrintSupport import QPrintDialog, QPrintPreviewWidget, QPrinter, QPrinterInfo
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QLabel, QLineEdit, QMessageBox,
                             QTabWidget, QToolBar, QVBoxLayout)

from reports.ReportHelpers import ReportHelpers
import traceback


_activeLoaders = set()   # keeps a running loader alive even if its dialog closes

class _Loader(QThread):
    loaded = pyqtSignal(object)

    def __init__(self, fetch, items):
        super().__init__()
        self._fetch, self._items = fetch, list(items)

    def run(self):
        for item in self._items:
            if self.isInterruptionRequested():
                return
            try:
                self.loaded.emit(self._fetch(item))
            except Exception:
                traceback.print_exc()
                self.loaded.emit(None)     # keeps the progress counter moving


class DialogPrintPreview(QDialog):
    """One preview dialog for any number of documents, each in its own tab. A tab is
    either a ReportPrintJob (`addPrintJob`) or an existing PDF file (`addPdf`)."""

    PDF_PRINT_DPI = 300   # cap when rasterizing a PDF for the printer

    class _PdfTab:
        def __init__(self, widget, document, name, path):
            self.widget, self.document, self.name, self.path = widget, document, name, path

    class _PrintJobTab:
        def __init__(self, widget, job, printer, name):
            self.widget, self.job, self.printer, self.name = widget, job, printer, name
            self.tempPath = None
            self.fitted = False

    def __init__(self, parent=None, title='Preview'):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(int(screen.width() * 0.8), int(screen.height() * 0.85))

        # One printer shared by every tab (previews and printing), so the print dialog
        # selection (printer, copies, color, duplex) applies to all documents.
        self.printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        self._previewPrinters = []   # one per preview widget; must outlive the widgets
        defaultInfo = QPrinterInfo.defaultPrinter()
        if not defaultInfo.isNull():
            self.printer.setPrinterName(defaultInfo.printerName())
        self.printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        self.printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        self.printer.setFullPage(True)
        
        self._items: list = []
        self._loader = None
        self._done = self._total = 0

        self.tabs = QTabWidget(self)
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setVisible(False)
        self.tabs.currentChanged.connect(lambda _: self._sync())
        self.tabs.tabCloseRequested.connect(self._onTabCloseRequested)

        topBar = QToolBar(self)
        topBar.setProperty('class', 'top-bar')
        topBar.setMovable(False)
        topBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)

        def addAction(slot, iconName=None, shortcut=None, group=None, checked=None, tip=None):
            a = QAction(self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
                tip = (tip + f'  ({shortcut})').strip()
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

        addAction(tip='Print', slot=self.printCurrent, iconName='print', shortcut='Ctrl+P')
        addAction(tip='Print All', slot=self.printAll, iconName='printer', shortcut='Ctrl+Shift+P')
        addAction(tip='Save as PDF', slot=self.saveCurrent, iconName='floppy-disk', shortcut='Ctrl+S')
        addAction(tip='Save All as PDF', slot=self.saveAll, iconName='save-all', shortcut='Ctrl+Shift+S')
        addAction(tip='Open in external PDF viewer', slot=self.openExternal, iconName='external-link', shortcut='Ctrl+O')
        topBar.addSeparator()

        addAction(tip='Zoom Out', slot=lambda: self._zoom('out'), iconName='zoom-out', shortcut='Ctrl+-')
        self.zoomLabel = QLabel('100%')
        self.zoomLabel.setMinimumWidth(52)
        self.zoomLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        topBar.addWidget(self.zoomLabel)
        addAction(tip='Zoom In', slot=lambda: self._zoom('in'), iconName='zoom-in', shortcut='Ctrl++')
        addAction(tip='Fit Width', slot=lambda: self._zoom('width'), iconName='fit-width')
        addAction(tip='Fit Page', slot=lambda: self._zoom('page'), iconName='fit-page', shortcut='Ctrl+0')
        topBar.addSeparator()

        addAction(tip='Prev Page', slot=lambda: self.goto(self._currentPage() - 1), iconName='arrow-left', shortcut='PgUp')
        self.pageEdit = QLineEdit('1')
        self.pageEdit.setFixedWidth(48)
        self.pageEdit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pageEdit.setValidator(QIntValidator(1, 9999, self))
        self.pageEdit.returnPressed.connect(lambda: self.goto(int(self.pageEdit.text() or 1)))
        topBar.addWidget(self.pageEdit)
        self.pageLabel = QLabel(' of 1 ')
        topBar.addWidget(self.pageLabel)
        addAction(tip='Next Page', slot=lambda: self.goto(self._currentPage() + 1), iconName='arrow-right', shortcut='PgDown')
        topBar.addSeparator()

        self.viewGroup = QActionGroup(self)
        self.viewGroup.setExclusive(True)
        self.singleAction = addAction(tip='Single Page', slot=lambda: self.setViewMode('single'),
                                      iconName='page-single', group=self.viewGroup, checked=True)
        self.allAction = addAction(tip='All Pages', slot=lambda: self.setViewMode('all'),
                                   iconName='page-all', group=self.viewGroup)


        # Global Shortcuts
        def bindShortcut(keys, slot):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
            return sc

        # --- Tab Navigation ---
        bindShortcut('Ctrl+Tab', lambda: self._cycleTab(1))
        bindShortcut('Ctrl+Shift+Tab', lambda: self._cycleTab(-1))
        bindShortcut('Ctrl+W', lambda: self._onTabCloseRequested(self.tabs.currentIndex()))
        bindShortcut('Ctrl+F4', lambda: self._onTabCloseRequested(self.tabs.currentIndex()))

        # Jump directly to tabs 1–8, and Ctrl+9 for the last tab (browser/PDF standard)
        for i in range(1, 9):
            bindShortcut(f'Ctrl+{i}', lambda idx=i-1: self.tabs.setCurrentIndex(idx))
        bindShortcut('Ctrl+9', lambda: self.tabs.setCurrentIndex(self.tabs.count() - 1))

        # --- Page Navigation Shortcuts ---
        bindShortcut('Home', lambda: self.goto(1))
        bindShortcut('End', lambda: self.goto(self._pageCount(self._active())))
        bindShortcut('Ctrl+G', lambda: self.pageEdit.setFocus())

        lyt = QVBoxLayout(self)
        lyt.setContentsMargins(0, 0, 0, 0)
        lyt.setSpacing(0)
        lyt.addWidget(topBar)
        lyt.addWidget(self.tabs, 1)

    # ------------------------------------------------------------------ adding / removing tabs

    def addPrintJob(self, job, title=''):
        if job is None:
            return -1
        printer = job.newPrinter()               # own printer: previews must never share one
        self._previewPrinters.append(printer)
        preview = QPrintPreviewWidget(printer, self)
        preview.setViewMode(QPrintPreviewWidget.ViewMode.SinglePageView)
        preview.paintRequested.connect(job.paint)
        preview.previewChanged.connect(self._sync)
        name = title or job.filePrefix.rstrip('-') or 'Report'
        return self._addTab(self._PrintJobTab(preview, job, printer, name))

    def _paintJob(self, job, printer):
        job.configure(printer)      # each job sets its own A4 orientation on the shared printer
        job.paint(printer)

    def addPdf(self, path, title=''):
        """Add an existing PDF file as a tab. Raises if it can't be opened."""
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            raise FileNotFoundError(f'PDF file not found: {path}')

        document = QPdfDocument(self)
        view = QPdfView(self)
        view.setDocument(document)
        view.setPageMode(QPdfView.PageMode.MultiPage)
        view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        view.pageNavigator().currentPageChanged.connect(self._sync)

        name = title or os.path.splitext(os.path.basename(path))[0]
        tab = self._PdfTab(view, document, name, path)
        error = document.load(path)
        if error != QPdfDocument.Error.None_:
            view.deleteLater()
            document.deleteLater()
            raise RuntimeError(f'Could not load PDF: {path} ({error.name})')
        return self._addTab(tab)

    def _addTab(self, tab):
        self._items.append(tab)
        index = self.tabs.addTab(tab.widget, tab.name)
        if self.tabs.count() == 1:
            self.tabs.setCurrentIndex(index)
        self.tabs.tabBar().setVisible(self.tabs.count() > 1)
        self._sync()
        return index

    def removeTab(self, index=None):
        index = self.tabs.currentIndex() if index is None else index
        if not 0 <= index < self.tabs.count():
            return
        widget = self.tabs.widget(index)
        tab = next((i for i in self._items if i.widget is widget), None)
        if tab:
            self._items.remove(tab)
            self.tabs.removeTab(index)
            tab.widget.deleteLater()
            if isinstance(tab, self._PdfTab):
                tab.document.deleteLater()
        self.tabs.tabBar().setVisible(self.tabs.count() > 1)
        self._sync()

    def _onTabCloseRequested(self, index):
        self.removeTab(index)
        if not self._items:
            self.reject()

    # ------------------------------------------------------------------ state

    def _active(self):
        widget = self.tabs.currentWidget()
        return next((i for i in self._items if i.widget is widget), None)

    def _sync(self, *_):
        item = self._active()
        if not item:
            self.pageEdit.setText('0')
            self.pageLabel.setText(' of 0 ')
            self.zoomLabel.setText('100%')
            return

        view = item.widget
        if isinstance(item, self._PrintJobTab):
            n, page, zoom = max(view.pageCount(), 1), view.currentPage(), view.zoomFactor()
            single = view.viewMode() == QPrintPreviewWidget.ViewMode.SinglePageView
            if not item.fitted and view.pageCount() > 0:     # first render: fit to width
                item.fitted = True
                QTimer.singleShot(0, lambda t=item: self._fitPrintTab(t))
        else:
            n, page, zoom = max(item.document.pageCount(), 1), view.pageNavigator().currentPage() + 1, view.zoomFactor()
            single = view.pageMode() == QPdfView.PageMode.SinglePage

        (self.singleAction if single else self.allAction).setChecked(True)
        self.pageEdit.setText(str(page))
        self.pageLabel.setText(f' of {n} ')
        self.zoomLabel.setText(f'{round(zoom * 100)}%')

    def _fitPrintTab(self, tab):
        if tab in self._items:
            tab.widget.fitToWidth()
            tab.widget.setCurrentPage(1)
            self._sync()

    def _currentPage(self):
        item = self._active()
        if not item:
            return 1
        if isinstance(item, self._PrintJobTab):
            return item.widget.currentPage()
        return item.widget.pageNavigator().currentPage() + 1

    def _pageCount(self, item):
        return item.widget.pageCount() if isinstance(item, self._PrintJobTab) else item.document.pageCount()

    # ------------------------------------------------------------------ async loading

    def loadAsync(self, items, fetch, add):
        """fetch(item) runs in a worker thread (network / file work only, NO Qt objects);
        its result is passed to add(data), which runs in the GUI thread (build tabs there)."""
        self._baseTitle = self.windowTitle()
        self._add, self._done, self._total = add, 0, len(items)
        loader = self._loader = _Loader(fetch, items)
        _activeLoaders.add(loader)
        loader.loaded.connect(self._onLoaded)
        loader.finished.connect(lambda l=loader: _activeLoaders.discard(l))
        self._updateLoadTitle()
        loader.start()

    def _onLoaded(self, data):
        self._done += 1
        if data is not None:
            try:
                self._add(data)
            except Exception:
                traceback.print_exc()
        self._updateLoadTitle()

    def _updateLoadTitle(self):
        self.setWindowTitle(self._baseTitle if not self._isLoading()
                            else f'{self._baseTitle} - loading {self._done}/{self._total}')

    def _isLoading(self):
        return self._loader is not None and self._done < self._total

    def _warnLoading(self):
        QMessageBox.information(self, 'Loading', 'Still loading documents, please wait.')

    def done(self, result):
        if self._loader and self._loader.isRunning():
            self._loader.loaded.disconnect(self._onLoaded)
            self._loader.requestInterruption()      # stops after the current record
        super().done(result)

    # ------------------------------------------------------------------ navigation / zoom / view

    def goto(self, page):
        item = self._active()
        if not item:
            return
        page = min(max(page, 1), max(self._pageCount(item), 1))
        if isinstance(item, self._PrintJobTab):
            item.widget.setCurrentPage(page)
        else:
            item.widget.pageNavigator().jump(page - 1, QPointF(0, 0))   # zoom 0 = keep current
        self._sync()

    def _zoom(self, mode):
        item = self._active()
        if not item:
            return
        view = item.widget
        if isinstance(item, self._PrintJobTab):
            {'in': view.zoomIn, 'out': view.zoomOut, 'width': view.fitToWidth, 'page': view.fitInView}[mode]()
        elif mode in ('in', 'out'):
            view.setZoomMode(QPdfView.ZoomMode.Custom)
            view.setZoomFactor(view.zoomFactor() * (1.2 if mode == 'in' else 1 / 1.2))
        else:
            view.setZoomMode(QPdfView.ZoomMode.FitToWidth if mode == 'width' else QPdfView.ZoomMode.FitInView)
        self._sync()

    def setViewMode(self, mode):
        item = self._active()
        if not item:
            return
        single = mode == 'single'
        if isinstance(item, self._PrintJobTab):
            item.widget.setViewMode(QPrintPreviewWidget.ViewMode.SinglePageView if single
                                    else QPrintPreviewWidget.ViewMode.AllPagesView)
        else:
            item.widget.setPageMode(QPdfView.PageMode.SinglePage if single else QPdfView.PageMode.MultiPage)
        self._sync()

    def _cycleTab(self, shift: int):
        targetIdx = (self.tabs.currentIndex() + shift) % self.tabs.count()
        self.tabs.setCurrentIndex(targetIdx)

    # ------------------------------------------------------------------ printing

    def _askPrinter(self) -> bool:
        dlg = QPrintDialog(self.printer, self)
        return bool(dlg.exec())

    def printCurrent(self):
        item = self._active()
        if item and self._askPrinter():
            self._printItems([item])

    def printAll(self):
        if self._isLoading():
            return self._warnLoading()
        if self._items and self._askPrinter():
            self._printItems(self._items.copy())

    def _printItems(self, items):
        errors = []
        for item in items:
            try:
                self.printer.setDocName(item.name)
                if isinstance(item, self._PrintJobTab):
                    item.job.configure(self.printer)
                    if not item.job.paint(self.printer):
                        raise RuntimeError('Printer is not available')
                else:
                    self._printPdf(item)
            except Exception as e:
                errors.append(f'{item.name}: {e}')
        if errors:
            QMessageBox.warning(self, 'Print', 'Could not print:\n\n' + '\n'.join(errors))

    def _printPdf(self, item):
        printer = self.printer
        painter = QPainter(printer)
        if not painter.isActive():
            raise RuntimeError('Printer is not available')
        pageRect = printer.pageRect(QPrinter.Unit.DevicePixel)
        ratio = min(printer.resolution(), self.PDF_PRINT_DPI) / printer.resolution()
        for page in range(item.document.pageCount()):
            if page:
                printer.newPage()
            pt = item.document.pagePointSize(page)
            scale = min(pageRect.width() / pt.width(), pageRect.height() / pt.height())
            w, h = pt.width() * scale, pt.height() * scale
            target = QRectF(pageRect.x() + (pageRect.width() - w) / 2.0,
                            pageRect.y() + (pageRect.height() - h) / 2.0, w, h)
            image = item.document.render(page, QSize(max(int(w * ratio), 1), max(int(h * ratio), 1)))
            if image.isNull():
                continue
            painter.fillRect(target, Qt.GlobalColor.white)
            painter.drawImage(target, image)
        painter.end()

    # ------------------------------------------------------------------ saving / external

    @staticmethod
    def _safeName(name):
        return re.sub(r'[<>:"/\\|?*#]+', '-', os.path.basename(name or '')).strip() or 'Preview'

    def saveCurrent(self):
        item = self._active()
        if not item:
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Save PDF', f'{self._safeName(item.name)}.pdf', 'PDF (*.pdf)')
        if path:
            self._saveItem(item, path, showError=True)

    def saveAll(self):
        if self._isLoading():
            return self._warnLoading()
        if not self._items:
            return
        directory = QFileDialog.getExistingDirectory(self, 'Select Destination Folder')
        if not directory:
            return
        errors = []
        for item in self._items:
            try:
                self._saveItem(item, self._uniquePath(directory, item.name))
            except Exception as e:
                errors.append(f'{item.name}: {e}')
        if errors:
            QMessageBox.warning(self, 'Save All', 'Some files could not be saved:\n\n' + '\n'.join(errors))
        else:
            QMessageBox.information(self, 'Save All', f'All files saved successfully to:\n{directory}')

    def _saveItem(self, item, path, showError=False):
        if not path.lower().endswith('.pdf'):
            path += '.pdf'
        try:
            if isinstance(item, self._PrintJobTab):
                item.job.toPdf(path)
            else:
                shutil.copy2(item.path, path)
        except Exception as e:
            if not showError:
                raise
            QMessageBox.warning(self, 'Save PDF', f'Could not save the file:\n{e}')

    def _uniquePath(self, directory, name):
        name = self._safeName(name)
        if name.lower().endswith('.pdf'):
            name = name[:-4]
        path, counter = os.path.join(directory, f'{name}.pdf'), 1
        while os.path.exists(path):
            path = os.path.join(directory, f'{name} ({counter}).pdf')
            counter += 1
        return path

    def openExternal(self):
        item = self._active()
        if not item:
            return
        try:
            if isinstance(item, self._PrintJobTab):
                if not item.tempPath or not os.path.isfile(item.tempPath):
                    item.tempPath = item.job.toTempPdf()
                path = item.tempPath
            else:
                path = item.path
            ReportHelpers.openPDF(path, inApp=False)
        except Exception as e:
            QMessageBox.warning(self, 'Open in App', f'Could not open the file:\n{e}')