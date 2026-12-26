"""Authentication endpoint wrappers: login and password reset.

Mixed into ``ClientRequests`` (see ``network/clientRequests.py``).
"""

from network.requestConfig import SERVER_URL, VERIFY, TIMEOUT, FILE_TIMEOUT, extractError
import requests
from network.RequestWorker import async_request
from models.User import User


class AuthRequests:
    """Mixin providing authentication-related endpoints.

    Combined with the other ``*Requests`` mixins into ``ClientRequests``.
    """

    @async_request
    def login(username, password) -> tuple[str, User]:
        """Authenticate a user via POST /login using HTTP Basic Auth.

        On success returns ``(None, User)`` with the logged-in user's data and
        the given password stashed on it for subsequent Basic Auth calls; on
        failure returns ``(err, None)``.
        """
        response = None
        try:
            response = requests.post(f'{SERVER_URL}/login', auth=(username, password), verify=VERIFY, timeout=TIMEOUT)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            err = extractError(response, e)
            return f"Login request failed\n{err}\n", None

        if data.get("success"):
            user = User().setAll(data.get('user'))
            user.setPassword(password)
            return None, user
        else:
            err = extractError(response)
            return f"Login Failed! Incorrect username or password\n{err}", None

    @async_request
    def requestResetPassword(username: str):
        """POST /reset-password-request. Returns an error message, or None."""
        response = None
        try:
            response = requests.post(f'{SERVER_URL}/reset-password-request',
                                     json={'username': username}, verify=VERIFY, timeout=TIMEOUT)
            data = response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            return f"Password reset request failed\n{extractError(response, e)}"
        if not response.ok or not data.get("success"):
            return data.get("error") or "Password reset request failed"
        return None

    @async_request
    def verifyResetCode(username: str, code: str):
        """POST /reset-password-verify. Returns (error message, reset token)."""
        response = None
        try:
            response = requests.post(f'{SERVER_URL}/reset-password-verify',
                                     json={'username': username, 'verification-code': code},
                                     verify=VERIFY, timeout=TIMEOUT)
            data = response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            return f"Code verification failed\n{extractError(response, e)}", None
        if not response.ok or not data.get("success"):
            return data.get("error") or "Code verification failed", None
        return None, data.get("reset-token")

    @async_request
    def resetPassword(username: str, newPassword: str, token: str):
        """POST /reset-password. Returns an error message, or None."""
        response = None
        try:
            response = requests.post(f'{SERVER_URL}/reset-password',
                                     json={'username': username, 'new-password': newPassword, 'reset-token': token},
                                     verify=VERIFY, timeout=TIMEOUT)
            data = response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            return f"Password reset failed\n{extractError(response, e)}"
        if not response.ok or not data.get("success"):
            return data.get("error") or "Password reset failed"
        return None

