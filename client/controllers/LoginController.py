"""Login logic: remembered credentials, server requests, language and guest user.
LoginController connects them to the pages. No widgets in here."""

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


def verifyResetCode(username, code, callback):
    from network.clientRequests import ClientRequests
    ClientRequests.verifyResetCode(username, code, callback=callback)


def resetPassword(username, newPassword, token, callback):
    from network.clientRequests import ClientRequests
    ClientRequests.resetPassword(username, newPassword, token, callback=callback)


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
    """Connects the login pages to the server and the stored credentials."""
    on_login_success = pyqtSignal(object)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        login_, forgot, guest = window.loginPage, window.forgotPage, window.guestPage
        login_.loginRequested.connect(self._login)
        login_.usernameSelected.connect(self._fillPassword)
        forgot.codeRequested.connect(self._requestCode)
        forgot.codeSubmitted.connect(self._verifyCode)
        forgot.passwordSubmitted.connect(self._resetPassword)
        guest.submitted.connect(self._loginAsGuest)
        window.refreshRequested.connect(self.refresh)
        guest.setDepartments(departments())
        self.refresh()

    def refresh(self):
        usernames = rememberedUsernames()
        self.window.loginPage.setRememberedUsers(usernames)
        if usernames:
            self._fillPassword(usernames[0])

    def _fillPassword(self, username):
        password = None
        if username in rememberedUsernames():
            try:
                password = retrieveLoginCredentials(username)
            except KeyringError:
                pass
        self.window.loginPage.setPassword(password)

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

    def _resetCall(self, request, onSuccess, onError):
        """Run one reset request, ignoring the reply if the user has moved on."""
        page = self.window.forgotPage
        generation = page.generation

        def done(err, result=None):
            # Accept an (error, value) pair however async_request hands it over.
            if isinstance(err, tuple):
                err, result = err
            elif isinstance(result, tuple):
                err, result = result
            self.window.setBusy(False)
            if generation != page.generation:
                return
            if err:
                onError(err)
            else:
                onSuccess(result)

        self.window.setBusy(True)
        request(done)

    def _requestCode(self, username):
        page = self.window.forgotPage
        self._resetCall(lambda done: requestResetCode(username, done),
                        lambda _: page.codeSent(), page.codeRequestFailed)

    def _verifyCode(self, username, code):
        page = self.window.forgotPage
        self._resetCall(lambda done: verifyResetCode(username, code, done),
                        page.codeVerified, page.codeRejected)

    def _resetPassword(self, username, newPassword, token):
        page = self.window.forgotPage
        self._resetCall(lambda done: resetPassword(username, newPassword, token, done),
                        lambda _: page.passwordChanged(), page.passwordFailed)

    def _loginAsGuest(self, name, department):
        self.window.showLogin()
        self.on_login_success.emit(makeGuestUser(name, department))