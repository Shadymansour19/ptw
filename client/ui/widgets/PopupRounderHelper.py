from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QApplication, QWidget


class PopupRounder(QObject):
    """Removes sharp rectangular corners and native OS shadows from popup widgets."""

    TARGET_CLASSES = ("QTipLabel", "QMenu", "QComboBoxPrivateContainer", "QCalendarPopup")

    def __init__(self, target_classes: tuple[str, ...] | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.target_classes = target_classes or self.TARGET_CLASSES

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Polish and isinstance(obj, QWidget):
            if any(obj.inherits(cls_name) for cls_name in self.target_classes):
                self.make_roundable(obj)
        return super().eventFilter(obj, event)

    @staticmethod
    def make_roundable(widget: QWidget) -> None:
        """Direct method call to make any specific popup widget support transparent rounded corners."""
        if widget.windowFlags() & Qt.WindowType.NoDropShadowWindowHint:
            return
        widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        widget.setWindowFlags(
            widget.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )

    @classmethod
    def install(cls, app: QApplication, extra_classes: tuple[str, ...] = ()) -> "PopupRounder":
        """One-line setup on QApplication (parented to app so it won't be garbage collected)."""
        classes = cls.TARGET_CLASSES + extra_classes
        rounder = cls(target_classes=classes, parent=app)
        app.installEventFilter(rounder)
        return rounder