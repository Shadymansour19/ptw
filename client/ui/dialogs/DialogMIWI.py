from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QVBoxLayout

from ui.widgets.DragAndDrop import DragAndDrop
from ui.dialogs.DialogUpload import DialogUpload
from GlobalData import globalData


class DialogMIWI(QDialog):
    uploadRequest = pyqtSignal(list)            # list[tuple[localPath, saveName]]
    uploadProgress = pyqtSignal(str, int)       # saveName, percent
    uploadFinished = pyqtSignal(str, str)       # saveName, error ('' = success)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('MIWI Upload')

        lyt = QVBoxLayout(self)
        lyt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyt.setContentsMargins(4, 4, 4, 4)

        dragArea = DragAndDrop(extensions=['pdf'])
        dragArea.filesSelected.connect(self._handleFiles)

        lyt.addWidget(dragArea)

    def _handleFiles(self, paths: list[str]):
        # Names still uploading in background are taken too
        taken = set(globalData.allMIWIs)
        for other in self.findChildren(DialogUpload):
            taken |= other.pendingNames

        saveDialog = DialogUpload(self, localPaths=paths, title="Save MIWI as", invalidNames=taken, extensions=['pdf'])
        saveDialog.uploadRequest.connect(self.uploadRequest)
        self.uploadProgress.connect(saveDialog.uploadProgress)
        self.uploadFinished.connect(saveDialog.uploadFinished)
        saveDialog.sentToBackground.connect(self.hide)
        saveDialog.accepted.connect(self.accept)
        saveDialog.finished.connect(saveDialog.deleteLater)
        saveDialog.open()    # non-blocking, stays alive while hidden
