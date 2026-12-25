"""Login logic: remembered credentials, server requests, language and guest user.
LoginController connects them to the window's signals. No widgets in here."""

from PyQt6.QtCore import QObject, QSettings, QLocale, pyqtSignal
from PyQt6.QtWidgets import QApplication
import keyring
from keyring.errors import KeyringError

import helper.i18n as i18n
from helper.i18n import t

SERVICE_NAME = "PTW-login-credentials"
SETTINGS_REMEMBERED_USERS_KEY = "login/rememberedUsernames"


def rememberedUsernames() -> list[str]:
    value = QSettings("PTW", "PTW").value(SETTINGS_REMEMBERED_USERS_KEY, [], type=list)
    return [str(v) for v in value] if value else []


def _saveUsernames(usernames):
    QSettings("PTW", "PTW").setValue(SETTINGS_REMEMBERED_USERS_KEY, usernames)


def storeLoginCredentials(username: str, password: str):
    """Save to the OS keyring and move `username` to the front of the remembered list."""
    keyring.set_password(SERVICE_NAME, username, password)
    usernames = rememberedUsernames()
    if username in usernames:
        usernames.remove(username)
    usernames.insert(0, username)
    _saveUsernames(usernames)


def retrieveLoginCredentials(username: str) -> str:
    """Stored password from the OS keyring (None if absent)."""
    return keyring.get_password(SERVICE_NAME, username)


def forgetLoginCredentials(username: str):
    usernames = rememberedUsernames()
    if username in usernames:
        usernames.remove(username)
        _saveUsernames(usernames)
    try:
        keyring.delete_password(SERVICE_NAME, username)
    except KeyringError:
        pass


def login(username, password, callback):
    from network.clientRequests import ClientRequests
    ClientRequests.login(username, password, callback=callback)


def requestResetCode(username, callback):
    from network.clientRequests import ClientRequests
    ClientRequests.requestResetPassword(username, callback=callback)


def resetPassword(username, newPassword, code, callback):
    from network.clientRequests import ClientRequests
    ClientRequests.resetPassword(username, newPassword, code, callback=callback)


def applyUserLanguage(user):
    """Apply the user's language (or the OS locale) before the role window is built,
    so a previous user's Arabic layout is never inherited after a logout."""
    i18n.init(user.getLanguage() or QLocale.system().name()[:2])
    i18n.apply_layout(QApplication.instance())


def departments() -> list:
    from models.User import UserDepartments
    return list(UserDepartments)


def makeGuestUser(name, department):
    from models.User import User, UserRoles
    return User(username=name, name=name, role=UserRoles.GUEST,
                department=department, email='')


class LoginController(QObject):
    """Answers the login window's signals. It is a child of the window, so it lives as long."""

    on_login_success = pyqtSignal(object)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        window.loginRequested.connect(self._login)
        window.usernameSelected.connect(self._fillPassword)
        window.resetCodeRequested.connect(self._sendResetCode)
        window.passwordResetRequested.connect(self._resetPassword)
        window.guestRequested.connect(self._loginAsGuest)
        window.refreshRequested.connect(self.refresh)
        window.setDepartments(departments())
        self.refresh()

    def refresh(self):
        usernames = rememberedUsernames()
        self.window.setRememberedUsers(usernames)
        if usernames:
            self._fillPassword(usernames[0])

    def _fillPassword(self, username):
        password = None
        if username in rememberedUsernames():
            try:
                password = retrieveLoginCredentials(username)
            except KeyringError:
                pass
        self.window.setPassword(password)

    def _login(self, username, password, remember):
        def on_done(err, user):
            self.window.setWaiting(False)
            if err is not None:
                self.window.showError(err)
                return
            if remember:
                try:
                    storeLoginCredentials(username, password)
                except KeyringError as e:
                    self.window.showError(str(e))
            applyUserLanguage(user)
            self.on_login_success.emit(user)

        self.window.setWaiting(True)
        login(username, password, on_done)

    def _sendResetCode(self, username, callback):
        requestResetCode(username, lambda err, _: callback(err))

    def _resetPassword(self, username, newPassword, code):
        def on_done(err, _):
            self.window.setBusy(False)
            if err:
                self.window.showError(err)
            else:
                self.window.passwordResetSucceeded()
                self.window.showSuccess(t("Your password has been reset successfully. You can now log in with your new password."))

        self.window.setBusy(True)
        resetPassword(username, newPassword, code, on_done)
    
    def _loginAsGuest(self, name, department):
        self.on_login_success.emit(makeGuestUser(name, department))
