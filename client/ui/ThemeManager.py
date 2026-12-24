from pathlib import Path

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtCore import Qt, QSettings, QDir
import qtawesome as qta
import sys
from PyQt6.QtCore import QFileSystemWatcher, QTimer
import enum


class ThemeManager:
    _instance = None

    class Types(enum.StrEnum):
        LIGHT = 'light'
        DARK = 'dark'
        SYSTEM = 'system'


    ICON_COLORS = {
        Types.LIGHT: dict(color="#41434D", color_active="#2E2F32", color_selected="#1f1f21", color_disabled="#6e717b"),
        Types.DARK:  dict(color='#cdd6f4', color_active='#cdd6f4', color_selected='#cdd6f4', color_disabled='#6c7086'),
    }

    GENERAL_COLORS = {
        Types.LIGHT: {
            'blue': '#8cace8',
            'yellow': '#ddda35', 
            'black': '#070707', 
            'red': '#ed5c5c', 
            'green': '#58a057', 
            'gray': '#838388', 
            'white': "#BFBFC4", 
        }, 
        Types.DARK: {
            'blue': '#8cace8',
            'yellow': '#ddda35', 
            'black': '#070707', 
            'red': '#ed5c5c', 
            'green': '#58a057', 
            'gray': '#838388', 
            'white': "#BFBFC4", 
        }, 
    }

    def __init__(self, app: QApplication = None, username: str = ''):
        if ThemeManager._instance is not None:
            raise RuntimeError("ThemeManager already created, use ThemeManager.instance()")
        ThemeManager._instance = self
        self.app = app
        self.username = username
        self.settings = QSettings("PTW", "PTW")
        self.current_theme = ThemeManager.Types.SYSTEM
        self.enable_hot_reload()

    @classmethod
    def instance(cls):
        if cls._instance is None:
            raise RuntimeError("Create ThemeManager in main() first")
        return cls._instance

    @staticmethod
    def resolve_system_theme() -> ThemeManager.Types:
        scheme = QGuiApplication.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return ThemeManager.Types.DARK
        elif scheme == Qt.ColorScheme.Light:
            return ThemeManager.Types.LIGHT
        else:
            return ThemeManager.Types.LIGHT

    def load_theme(self, theme=Types.SYSTEM):
        try:
            theme = ThemeManager.Types(theme)
        except (ValueError, TypeError):
            theme = ThemeManager.Types.SYSTEM
        
        self.current_theme = theme
        
        if theme == ThemeManager.Types.SYSTEM:
            theme = ThemeManager.resolve_system_theme()
        
        qta.set_defaults(**ThemeManager.ICON_COLORS[theme])
        
        style_dir = Path(__file__).resolve().parent / "styles"
        common_files = sorted((style_dir / "common").rglob("*.qss"))
        theme_files = sorted((style_dir / theme).rglob("*.qss"))

        styles = "\n".join(
            f.read_text(encoding="utf-8")
            for f in common_files + theme_files
        )

        # list all icons under current_theme
        prefix = f"{theme}-"
        iconNames = sorted(
            resource[len(prefix):-len(".svg")]
            for resource in QDir(":/icons").entryList()
            if resource.startswith(prefix) and resource.endswith(".svg")
        )

        styles += "\n" + "\n".join(
            f"QPushButton[iconName='{name}'], QToolButton[iconName='{name}'] {{ qproperty-icon: url(:/icons/{theme}-{name}.svg); }}"
            for name in iconNames
        )

        styles = styles.replace("@theme", theme)
        self.app.setStyleSheet(styles)
    
    def save_as_default_theme(self):
        self.settings.setValue(f"theme-{self.username}", self.current_theme)
        self.settings.setValue("theme", self.current_theme)                     # last logged in user theme

    def toggle_theme(self):
        if self.current_theme == ThemeManager.Types.SYSTEM:
            new_theme = ThemeManager.Types.DARK if ThemeManager.resolve_system_theme() == ThemeManager.Types.LIGHT else ThemeManager.Types.LIGHT
        else:
            new_theme = ThemeManager.Types.DARK if self.current_theme == ThemeManager.Types.LIGHT else ThemeManager.Types.LIGHT
        self.load_theme(new_theme)
        self.save_as_default_theme()

    def setUsername(self, username):
        self.username = username
        self.load_saved_theme()

    def load_saved_theme(self):
        theme = self.settings.value(f"theme-{self.username}", self.settings.value("theme", ThemeManager.Types.SYSTEM))
        self.load_theme(theme)


    def enable_hot_reload(self):
        style_dir = Path(__file__).resolve().parent / "styles"
        self._watcher = QFileSystemWatcher()
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._watchedFiles = [str(f) for f in style_dir.rglob("*.qss")]
        self._watcher.addPaths(self._watchedFiles)

        def reload():
            self.load_theme(self.current_theme)
            # editors often replace the file on save, which drops it from the watcher
            missing = [f for f in self._watchedFiles if f not in self._watcher.files()]
            if missing:
                self._watcher.addPaths(missing)

        self._timer.timeout.connect(reload)
        self._watcher.fileChanged.connect(lambda _: self._timer.start())

    def getGeneralColorCode(self, color: str):
        theme = self.current_theme
        if theme == ThemeManager.Types.SYSTEM:
            theme = ThemeManager.resolve_system_theme()
        return ThemeManager.GENERAL_COLORS[theme][color]
    
    def getThemedIcon(self, iconName: str):
        return ThemeManager.getIcon(self.current_theme, iconName)

    def setWidgetIcon(self, widget, iconName):
        widget.setProperty('iconName', iconName)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


    @staticmethod
    def getIcon(theme: ThemeManager.Types, iconName: str):
        if theme == ThemeManager.Types.SYSTEM:
            theme = ThemeManager.resolve_system_theme()
        return QIcon(f":/icons/{str(theme)}-{iconName}.svg")