import copy
from datetime import datetime
from PyQt6.QtCore import Qt, QDir, QFileInfo
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QMessageBox,
                              QGridLayout, QWidget, QPushButton, QLabel)
from PyQt6.QtGui import QFont, QKeySequence, QShortcut, QColor, QIcon

from helper.i18n import t
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
from ui.widgets.DragAndDrop import DragAndDrop
from ui.dialogs.DialogSaveAs import DialogSaveAs
from GlobalData import globalData
from ui.widgets.RefreshOverlay import RefreshOverlay


UploadBatch = list[tuple[str, str]]

class DialogMIWI(QDialog):
    uploadRequest = pyqtSignal(list)    # emits signal with list of type UploadBatch; i.e. multi uploads at a time.
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('MIWI Upload')

        lyt = QVBoxLayout(self)
        lyt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyt.setContentsMargins(4, 4, 4, 4)

        dragArea = DragAndDrop(extensions=['pdf'])
        dragArea.filesSelected.connect(self._handleFiles)

        lyt.addWidget(dragArea)
        self._refreshOverlay = RefreshOverlay(self)
        
    def _handleFiles(self, paths: list[str]):
        saveDialog = DialogSaveAs(self, localPaths=paths, title="Save MIWI as", invalidNames=globalData.allMIWIs)
        resp = saveDialog.exec()
        if resp == QDialog.DialogCode.Accepted:
            uploads: UploadBatch = [
                (path, saveName)
                for path, saveName in zip(paths, saveDialog.saveNames)
                if saveName
            ]
            self._refreshOverlay.showBusy()
            self.uploadRequest.emit(uploads)

    def uploadDone(self, errs: list[str]):
        self._refreshOverlay.hideBusy()
        if errs:
            QMessageBox.warning(self, t("Error"), "\n\n".join(errs))
        self.accept()

    def setUploadProgress(self, saveName: str, percent: int):
        print(f'{saveName}: {percent}')