"""Password field that never holds a retrieved password in its own text."""
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import QLineEdit, QToolButton

from ui.ThemeManager import ThemeManager
from helper.i18n import t


class PasswordLineEdit(QLineEdit):
    """Password field with a show/hide button. A password retrieved from the keyring is
    never placed in the widget's text (only a fixed-length sentinel), so it cannot be
    revealed, copied or read by accessibility tools. Read it with getPassword()."""

    _SENTINEL = '•' * 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self._visible = False
        self._realValue = ''

        self._btn = QToolButton(self)
        self._btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setToolTip(t("Show / hide password"))
        self._btn.clicked.connect(self._toggle_visibility)
        self._btn.setFixedSize(28, 28)
        self._btn.setProperty('class', 'password-show-hide')

        self.setEchoMode(QLineEdit.EchoMode.Password)
        self._update_icon()
        self.setTextMargins(0, 0, self._btn.width() + 4, 0)
        self.textEdited.connect(self._onTextEdited)

    def _toggle_visibility(self):
        if not self._btn.isEnabled():
            return
        self._visible = not self._visible
        self.setEchoMode(QLineEdit.EchoMode.Normal if self._visible else QLineEdit.EchoMode.Password)
        self._update_icon()

    def _onTextEdited(self, text):
        # First edit over a retrieved password: drop the placeholder, keep what was typed.
        if self._realValue:
            self._realValue = ''
            self.setText(text.replace(self._SENTINEL[0], ''))
        self.setToggleEnabled(True)

    def setRetrievedPassword(self, password: str):
        self._realValue = password or ''
        self.setText(self._SENTINEL if self._realValue else '')
        self.setToggleEnabled(not self._realValue)

    def getPassword(self) -> str:
        return self._realValue or self.text()

    def setToggleEnabled(self, enabled: bool):
        self._btn.setEnabled(enabled)
        if not enabled and self._visible:
            self._visible = False
            self.setEchoMode(QLineEdit.EchoMode.Password)
            self._update_icon()

    def _update_icon(self):
        ThemeManager.instance().setWidgetIcon(self._btn, 'eye' if self._visible else 'eye-slash')
        self._btn.setIconSize(QSize(18, 18))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._btn.move(self.width() - self._btn.width() - 4, (self.height() - self._btn.height()) // 2)