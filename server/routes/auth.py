"""Authentication routes (/login, /reset-password-request, /reset-password,
/events) and getVerifiedUser(), the shared HTTP Basic Auth primitive every
other route module calls to authenticate and authorize a request."""

import os
import queue
import threading
from time import time, sleep
from flask import Blueprint, request, jsonify, Response, stream_with_context
from flask_mail import Message

import sse
from core import app, mail, log, userDB
from GlobalData import globalData
from models.User import User, UserRoles
from utils import objToDict
import hashlib
import hmac
import secrets


authBp = Blueprint("auth", __name__)


resetCodes = {}     # username -> {"code", "sentAt", "attempts"}
resetTokens = {}    # username -> (sha256 of token, issuedAt)
resetRequests = {}  # username -> times of recent code requests
_resetLock = threading.Lock()

_RESET_CODE_TTL = 15 * 60
_RESET_TOKEN_TTL = 10 * 60
_RESET_MAX_ATTEMPTS = 5
_RESET_COOLDOWN = 60
_RESET_MAX_PER_HOUR = 5
_RESET_CODE_PRUNE_INTERVAL = 5 * 60


def _fields(*names):
    """The named string fields of the JSON body, or None if any is missing."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None
    values = [payload.get(n) for n in names]
    return values if all(isinstance(v, str) and v for v in values) else None


def _fail(message, status=400):
    return jsonify({"success": False, "error": message}), status


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _sendCodeInBackground(username, email, code):
    try:
        _sendResetPasswordEmail(username, email, code)
        log.info("Password reset code sent: username='%s'", username)
    except Exception as e:
        log.error("Failed to send reset email for username='%s': %s", username, e, exc_info=True)


def getVerifiedUser(auth) -> User:
    """Resolve HTTP Basic Auth credentials to a User, the shared check every
    route calls via `getVerifiedUser(request.authorization)` before deciding
    whether/how to serve a request.

    Checks the real `users` table first via userDB.getVerifiedUser (bcrypt
    password verification): if a matching user exists, it is returned only
    when active (deactivated accounts are rejected on every request, not just
    login). Otherwise, if no password was supplied and the username does not
    belong to any real account, an ephemeral, non-persisted User with role
    GUEST is constructed and returned instead — a guest can never shadow or
    spoof a real username, since the real-account check takes priority.

    Args:
        auth: request.authorization (werkzeug Authorization), or any object
            exposing .username/.password.

    Returns:
        The authenticated (or guest) User, or None if credentials are missing,
        invalid, or belong to a deactivated/colliding account.
    """
    try:
        username = auth.username
        password = auth.password
    except AttributeError:
        return None
    if not username:
        return None

    user = userDB.getVerifiedUser(username, password)
    if user is not None:
        # Deactivated accounts are rejected on every authenticated request, not just login.
        return user if user.getIsActive() else None

    # Guests aren't registered accounts: any username that isn't a real,
    # password-protected account is allowed through unauthenticated as a GUEST.
    # This never shadows a real account, since isUsernameExists() takes priority above.
    if not password and not userDB.isUsernameExists(username):
        return User(username=username, name=username, role=UserRoles.GUEST, department='')
    return None


@authBp.get("/events")
def sse_stream():
    """GET /events: open a Server-Sent Events stream for the authenticated
    user (any valid user or guest, via getVerifiedUser). Registers a per-role
    queue with sse.registerClient, streams "event: <object>\\ndata: <json>"
    messages as they're broadcast (with periodic heartbeats when idle), and
    unregisters the queue on disconnect. Returns 401 JSON if unauthorized."""
    user = getVerifiedUser(request.authorization)
    if user is None:
        log.warning("SSE connection rejected: unauthorized (ip=%s)", request.remote_addr)
        return jsonify({"success": False, "error": "Unauthorized"}), 401
    role = user.getRole()
    q = sse.registerClient(role)
    log.info("SSE client connected: user='%s' role=%s total_for_role=%d", user.getUsername(), role, sse.clientCount(role))

    def generate():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    yield q.get(timeout=30)
                except queue.Empty:
                    yield ": heartbeat\n\n"
        finally:
            sse.unregisterClient(role, q)
            log.info("SSE client disconnected: user='%s' role=%s", user.getUsername(), role)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@authBp.route("/login", methods=["POST"])
def login():
    """POST /login: authenticate via HTTP Basic Auth credentials (not a JSON
    body). No prior auth required — this route establishes it. Returns 403 if
    the account exists but is inactive, 401 on invalid credentials, 400 on a
    malformed request, or 200 with the serialized user on success."""
    try:
        auth = request.authorization
        username = auth.username if auth else None
        password = auth.password if auth else None
        user = userDB.getVerifiedUser(username, password)
        if user:
            if not user.getIsActive():
                log.warning("Login rejected: user='%s' account is not active (ip=%s)", username, request.remote_addr)
                return jsonify({"success": False, "error": "Your account is not active. Please contact an administrator."}), 403
            log.info("Login successful: user='%s' role=%s", username, user.getRole())
            return jsonify({"success": True, "user": objToDict(user)})
        log.warning("Login failed: invalid credentials for username='%s' (ip=%s)", username, request.remote_addr)
        return jsonify({"success": False, "error": "Invalid username or password"}), 401
    except Exception as e:
        log.error("Login request error: %s (ip=%s)", e, request.remote_addr, exc_info=True)
        return jsonify({"success": False, "error": "Invalid request format"}), 400


def _sendResetPasswordEmail(username, userEmail, code):
    """Build and synchronously send the HTML password-reset verification code
    email to userEmail via Flask-Mail (blocks the calling request)."""
    msg = Message(
        subject='PTW Reset Password Verification Code',
        sender=os.environ.get('MAIL_USERNAME'),
        recipients=[userEmail],
        cc=['shady.abdelhady@rashpetco.com'],
        html=f'''<!DOCTYPE html>
            <html lang="en">
            <head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
            <body style="margin:0;padding:0;background-color:#f4f4f4;font-family:Arial,sans-serif;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#f4f4f4;padding:40px 0;">
                <tr><td align="center">
                <table width="600" cellpadding="0" cellspacing="0" style="background-color:#ffffff;border-radius:8px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08);">

                    <!-- Header -->
                    <tr>
                    <td style="background-color:#1a3a5c;padding:28px 40px;text-align:center;">
                        <h1 style="margin:0;color:#ffffff;font-size:22px;letter-spacing:1px;">PTW</h1>
                        <p style="margin:4px 0 0;color:#a8c4e0;font-size:13px;">Permit to Work System</p>
                    </td>
                    </tr>

                    <!-- Body -->
                    <tr>
                    <td style="padding:40px 40px 32px;">
                        <h2 style="margin:0 0 12px;color:#1a3a5c;font-size:18px;">Password Reset Request</h2>
                        <p style="margin:0 0 24px;color:#555555;font-size:14px;line-height:1.6;">
                        We received a request to reset the password for your account.<br>
                        Use the verification code below to complete the process. This code is valid for <strong>15 minutes</strong>.
                        </p>

                        <!-- Code box -->
                        <table width="100%" cellpadding="0" cellspacing="0">
                        <tr><td align="center" style="padding:8px 0 32px;">
                            <div style="display:inline-block;background-color:#f0f5fb;border:1px solid #c5d8ee;border-radius:8px;padding:20px 48px;">
                            <p style="margin:0 0 4px;color:#6b7280;font-size:11px;letter-spacing:2px;text-transform:uppercase;">Verification Code</p>
                            <p style="margin:0;color:#1a3a5c;font-size:36px;font-weight:bold;letter-spacing:10px;">{code}</p>
                            </div>
                        </td></tr>
                        </table>

                        <p style="margin:0;color:#888888;font-size:13px;line-height:1.6;">
                        If you did not request a password reset, please ignore this email or contact your system administrator immediately.<br>
                        <strong>Do not share this code with anyone.</strong>
                        </p>
                    </td>
                    </tr>

                    <!-- Footer -->
                    <tr>
                    <td style="background-color:#f8f9fa;border-top:1px solid #e9ecef;padding:20px 40px;text-align:center;">
                        <p style="margin:0;color:#aaaaaa;font-size:12px;">
                        This is an automated message from the PTW System. Please do not reply to this email.
                        </p>
                    </td>
                    </tr>

                </table>
                </td></tr>
            </table>
            </body>
            </html>''',
    )
    with app.app_context():
        mail.send(msg)


@authBp.route("/reset-password-request", methods=["POST"])
def requestResetPassword():
    """Body {"username"}. Same reply whether or not the account exists."""
    fields = _fields('username')
    if not fields:
        return _fail("No username specified")
    username, = fields

    try:
        email = globalData.allUsers[username].getEmail()
    except Exception:
        email = None
    code = f"{secrets.randbelow(10**6):06d}"

    with _resetLock:
        now = time()
        recent = [ts for ts in resetRequests.get(username, []) if now - ts < 3600]
        if (recent and now - recent[-1] < _RESET_COOLDOWN) or len(recent) >= _RESET_MAX_PER_HOUR:
            return _fail("Please wait before requesting another code", 429)
        resetRequests[username] = recent + [now]
        resetTokens.pop(username, None)
        if email:
            resetCodes[username] = {"code": code, "sentAt": now, "attempts": 0}

    if email:
        # Sent off-thread so the response time doesn't reveal whether the account exists.
        threading.Thread(target=_sendCodeInBackground, args=(username, email, code), daemon=True).start()
    else:
        log.warning("Password reset requested with no email: username='%s' (ip=%s)", username, request.remote_addr)
    return jsonify({"success": True, "message": "If the account exists, a code was sent to its email"})


@authBp.route("/reset-password-verify", methods=["POST"])
def verifyResetCode():
    """Body {"username", "verification-code"}. Returns a single-use "reset-token"."""
    fields = _fields('username', 'verification-code')
    if not fields:
        return _fail("Missing required fields")
    username, code = fields

    with _resetLock:
        entry = resetCodes.get(username)
        if not entry or time() - entry["sentAt"] > _RESET_CODE_TTL:
            resetCodes.pop(username, None)
            return _fail("Invalid or expired code")
        if not hmac.compare_digest(code.encode(), entry["code"].encode()):
            entry["attempts"] += 1
            log.warning("Password reset: wrong code for username='%s' (ip=%s)", username, request.remote_addr)
            if entry["attempts"] >= _RESET_MAX_ATTEMPTS:
                resetCodes.pop(username, None)
                return _fail("Too many wrong attempts. Request a new code")
            return _fail("Invalid or expired code")
        resetCodes.pop(username, None)
        token = secrets.token_urlsafe(32)
        resetTokens[username] = (_hash(token), time())
    return jsonify({"success": True, "reset-token": token})


@authBp.route("/reset-password", methods=["POST"])
def resetPassword():
    """Body {"username", "new-password", "reset-token"}."""
    fields = _fields('username', 'new-password', 'reset-token')
    if not fields:
        return _fail("Missing required fields")
    username, newPassword, token = fields

    with _resetLock:
        entry = resetTokens.get(username)
        if (not entry or time() - entry[1] > _RESET_TOKEN_TTL
                or not hmac.compare_digest(_hash(token), entry[0])):
            return _fail("Reset session expired. Start again")
        del resetTokens[username]   # claimed, so it can't be used twice

    try:
        userDB.updateUserPassword(username, newPassword)
    except Exception as e:
        log.error("Password reset DB update failed for username='%s': %s", username, e, exc_info=True)
        with _resetLock:
            resetTokens.setdefault(username, entry)
        return _fail("Could not update the password", 500)
    log.info("Password reset successful: username='%s'", username)
    return jsonify({"success": True, "message": "Password reset successfully"})


def _prune_reset_codes():
    while True:
        sleep(_RESET_CODE_PRUNE_INTERVAL)
        with _resetLock:
            now = time()
            for user in [u for u, e in resetCodes.items() if now - e["sentAt"] > _RESET_CODE_TTL]:
                del resetCodes[user]
            for user in [u for u, e in resetTokens.items() if now - e[1] > _RESET_TOKEN_TTL]:
                del resetTokens[user]
            for user in [u for u, ts in resetRequests.items() if now - ts[-1] > 3600]:
                del resetRequests[user]


threading.Thread(target=_prune_reset_codes, daemon=True, name="reset-codes-pruner").start()
