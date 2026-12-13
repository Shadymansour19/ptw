"""Small reusable UI building blocks and color helpers shared across the client's
dialogs: colored tab-bar buttons (`TabButton`)."""

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import (QToolButton, QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                              QLabel, QScrollArea, QSizePolicy)
from PyQt6.QtGui import QFont, QIcon, QColor
import qtawesome as qta


def lightenColor(color: QColor, amount: float = 0.4) -> QColor:
    """Blend `color` toward white by `amount` (0 = unchanged, 1 = pure white) and
    return the resulting QColor."""
    return QColor(
        int(color.red()   + (255 - color.red())   * amount),
        int(color.green() + (255 - color.green()) * amount),
        int(color.blue()  + (255 - color.blue())  * amount),
    )


def bestForegroundColor(bgColor: QColor) -> QColor:
    """Pick whichever of black/white reads better as text/icon color on top of `bgColor`,
    based on its perceived luminance (ITU-R BT.601 weights). Used to keep TabButton text
    legible against arbitrary, data-driven bar colors instead of a manually curated one."""
    luminance = 0.299 * bgColor.red() + 0.587 * bgColor.green() + 0.114 * bgColor.blue()
    return QColor('black') if luminance > 140 else QColor('white')




