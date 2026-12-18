from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QHBoxLayout, QWidget, QRadioButton, QButtonGroup)
import qtawesome as qta
from helper.i18n import t

class HBtnGroup(QWidget):
    selectionChanged = pyqtSignal(str)

    def __init__(self, options: list[str], parent=None):
        super().__init__(parent)

        self.options: list[str] = options

        lyt = QHBoxLayout(self)
        self.setLayout(lyt)
        self.setContentsMargins(0, 0, 0, 0)
        lyt.setContentsMargins(0, 0, 0, 0)

        self.btnGroup = QButtonGroup()
        self.btnGroup.setExclusive(True)
        self.btnGroup.idClicked.connect(lambda id: self.selectionChanged.emit(options[id]))

        btns: list[QRadioButton] = []
        for i, option in enumerate(options):
            btn = QRadioButton(option)
            btn.setProperty('class', 'in-group')
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            lyt.addWidget(btn)
            self.btnGroup.addButton(btn, i)
        self.btnGroup.button(0).setChecked(True)


    def getSelectedOption(self) -> str:
        return self.options[self.btnGroup.checkedId()]

    def setSelectedOption(self, option) -> None:
        try:
            i = self.options.index(option)
            self.btnGroup.button(i).setChecked(True)
        except ValueError:
            return

    def setEnabled(self, a0):
        super().setEnabled(a0)
        for btn in self.btnGroup.buttons():
            btn.setEnabled(a0)