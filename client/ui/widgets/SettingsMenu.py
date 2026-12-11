from PyQt6.QtCore import Qt, pyqtSignal, QPoint
from PyQt6.QtWidgets import (QPushButton, QMenu)
from PyQt6.QtGui import QAction, QActionGroup
import qtawesome as qta
from helper.utils import resource_path
from helper.i18n import t
from ui.ThemeManager import ThemeManager


class SettingsMenu(QMenu):
    profileSettingsRequest = pyqtSignal()
    themeChangeRequest = pyqtSignal(ThemeManager.Types)
    languageChangeRequest = pyqtSignal(str)
    logoutRequest = pyqtSignal()

    def __init__(self, btn: QPushButton, currentTheme: ThemeManager.Types = ThemeManager.Types.SYSTEM, currentLanguage: str = 'en'):
        super().__init__(btn)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setProperty('class', 'settings')

        self.btn = btn

        profile = QAction(qta.icon('fa6s.user'), t("My Profile"), self)
        profile.triggered.connect(lambda: self.profileSettingsRequest.emit())
        self.addAction(profile)

        self.addSeparator()

        appearance = self.addMenu(qta.icon('fa6s.palette'), t("Appearance"))
        appearance.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.dark = QAction(qta.icon('fa6s.moon'), t("Dark Theme"), self)
        self.light = QAction(qta.icon('fa6s.sun'), t("Light Theme"), self)
        self.system = QAction(qta.icon('fa6s.desktop'), t("System Default"), self)

        self.dark.setCheckable(True)
        self.light.setCheckable(True)
        self.system.setCheckable(True)
        self.setTheme(currentTheme)

        appearanceGroup = QActionGroup(self)
        appearanceGroup.setExclusive(True)
        appearanceGroup.addAction(self.dark)
        appearanceGroup.addAction(self.light)
        appearanceGroup.addAction(self.system)

        self.dark.triggered.connect(lambda: self.themeChangeRequest.emit(ThemeManager.Types.DARK))
        self.light.triggered.connect(lambda: self.themeChangeRequest.emit(ThemeManager.Types.LIGHT))
        self.system.triggered.connect(lambda: self.themeChangeRequest.emit(ThemeManager.Types.SYSTEM))

        appearance.addAction(self.dark)
        appearance.addAction(self.light)
        appearance.addAction(self.system)

        language = self.addMenu(qta.icon('fa5s.language'), t("Language"))
        language.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.english = QAction(t("English"), self)
        self.arabic = QAction(t("Arabic"), self)

        self.english.setCheckable(True)
        self.arabic.setCheckable(True)

        self.setLanguage(currentLanguage)
        
        languageGroup = QActionGroup(self)
        languageGroup.setExclusive(True)
        languageGroup.addAction(self.english)
        languageGroup.addAction(self.arabic)

        self.english.triggered.connect(lambda: self.languageChangeRequest.emit("en"))
        self.arabic.triggered.connect(lambda: self.languageChangeRequest.emit("ar"))

        language.addAction(self.english)
        language.addAction(self.arabic)

        self.addSeparator()

        logout = QAction(qta.icon('fa6s.arrow-right-from-bracket'), "Logout", self)
        logout.triggered.connect(lambda: self.logoutRequest.emit())

        self.addAction(logout)
        btn.clicked.connect(self.showMenu)


    def showMenu(self):
        # Popup above the sidebar button
        self.ensurePolished()
        self.adjustSize()

        pos = self.btn.mapToGlobal(
            QPoint(
                0,
                -self.sizeHint().height() - 8
            )
        )

        self.popup(pos)


    def setTheme(self, theme: ThemeManager.Types):
        if theme  == ThemeManager.Types.DARK:
            self.dark.setChecked(True)
        elif theme  == ThemeManager.Types.LIGHT:
            self.light.setChecked(True)
        else:
            self.system.setChecked(True)

    def setLanguage(self, language: str):
        if language == 'ar':
            self.arabic.setChecked(True)
        else:
            self.english.setChecked(True)

    