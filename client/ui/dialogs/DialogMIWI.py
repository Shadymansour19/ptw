import copy
from datetime import datetime
from PyQt6.QtCore import Qt, QDir, QFileInfo
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                              QGridLayout, QWidget, QPushButton, QLabel)
from PyQt6.QtGui import QFont, QKeySequence, QShortcut, QColor, QIcon

from helper.i18n import t
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
from ui.widgets.DragAndDrop import DragAndDrop

class DialogMIWI(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('MIWI')

        lyt = QVBoxLayout(self)
        lyt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyt.setContentsMargins(4, 4, 4, 4)

        dragArea = DragAndDrop(extensions=['pdf'])
        dragArea.filesSelected.connect(self.handle_files)

        lyt.addWidget(dragArea)
        
    def handle_files(self, paths: list[str]):
        print("Dropped files:", paths)
