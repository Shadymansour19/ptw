"""MIWI (Maintenance and Work Instructions) document endpoint wrappers: list,
download, and upload.

Mixed into ``ClientRequests`` (see ``network/clientRequests.py``).
"""

from network.requestConfig import SERVER_URL, VERIFY, TIMEOUT, FILE_TIMEOUT, extractError
import os
import requests
import tempfile
from network.RequestWorker import async_request
from models.User import User, UserDepartments
from requests_toolbelt.multipart.encoder import MultipartEncoder, MultipartEncoderMonitor


class DocumentRequests:
    """Mixin providing MIWI document endpoints.

    Combined with the other ``*Requests`` mixins into ``ClientRequests``.
    """

    @async_request
    def getMIWI(loggedUser: User, filename: str, department: UserDepartments = None) -> tuple[str, str]:
        """Download a MIWI PDF via GET /miwi and save it to a temp file.

        Returns ``(None, local_temp_path)`` on success, or ``(err, None)`` on failure.
        """
        response = None
        try:
            response = requests.get(
                f'{SERVER_URL}/miwi',
                auth=(loggedUser.getUsername(), loggedUser.getPassword()),
                json={'filename': filename, 'department': department or loggedUser.getDepartment()},
                verify=VERIFY, timeout=FILE_TIMEOUT
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            err = extractError(response, e)
            return f"Failed to download MIWI file\n{err}", None

        try:
            with tempfile.NamedTemporaryFile(delete=False, prefix=f'miwi-{filename}-', suffix='.pdf') as f:
                f.write(response.content)
                return None, f.name
        except Exception as e:
            # response.content here is the already-downloaded binary PDF, not JSON - the
            # failure is local (e.g. disk full/permission denied writing the temp file),
            # so use e's own message directly rather than trying (and failing) to parse it.
            return f"Failed to save MIWI file\n{e}", None

    @async_request
    def getAllMIWIs(loggedUser: User, department: UserDepartments = None) -> tuple[str, list[str]]:
        """List MIWI filenames via GET /miwis, optionally scoped by department.

        Returns ``(None, [filename, ...])`` on success, or ``(err, None)`` on failure.
        """
        response = None
        try:
            response = requests.get(
                f'{SERVER_URL}/miwis',
                auth=(loggedUser.getUsername(), loggedUser.getPassword()),
                json={'department': department or loggedUser.getDepartment()},
                verify=VERIFY, timeout=TIMEOUT
            )
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            err = extractError(response, e)
            return f"Failed to get MIWIs\n{err}", None

        if not data.get("success"):
            err = extractError(response)
            return f"Failed to get MIWIs\n{err}", None

        return None, data["miwis"]

    @async_request
    def uploadMIWI(loggedUser: User, filePath: str, savename: str = None, onProgress=None) -> str:
        """Upload a new MIWI PDF via POST /miwi, into the logged-in user's own department.

        Returns an error string, or None on success.
        """
        response = None
        # Without a filename in the multipart part, `requests` sends it as a plain form field
        # and the server answers "No file part in the request" - so fall back to the file's
        # own basename rather than ever sending None.
        savename = savename or os.path.basename(filePath)
        try:
            with open(filePath, 'rb') as f:
                encoder = MultipartEncoder(fields={
                    'department': loggedUser.getDepartment(),
                    'miwi': (savename, f, 'application/pdf'),
                })
                lastPercent = -1

                def report(monitor):
                    nonlocal lastPercent
                    percent = monitor.bytes_read * 100 // monitor.len
                    if onProgress and percent != lastPercent:
                        lastPercent = percent
                        onProgress(percent)

                body = MultipartEncoderMonitor(encoder, report)
                response = requests.post(
                    f'{SERVER_URL}/miwi',
                    auth=(loggedUser.getUsername(), loggedUser.getPassword()),
                    data=body,
                    headers={'Content-Type': body.content_type},
                    verify=VERIFY, timeout=FILE_TIMEOUT
                )
                response.raise_for_status()
                data = response.json()
        except requests.exceptions.RequestException as e:
            err = extractError(response, e)
            return f"Failed to upload MIWI file\n{err}"
        except Exception as e:
            err = extractError(response, e)
            return f"Failed to read MIWI file\n{err}"

        if not data.get("success"):
            err = extractError(response)
            return f"Failed to upload MIWI file\n{err}"

        return None

    @async_request
    def deleteMIWI(loggedUser: User, filename: str, department: UserDepartments = None) -> str:
        """Delete a MIWI PDF via DELETE /miwi, defaulting to the logged-in user's department.

        Returns an error string, or None on success.
        """
        response = None
        try:
            response = requests.delete(
                f'{SERVER_URL}/miwi',
                auth=(loggedUser.getUsername(), loggedUser.getPassword()),
                json={'filename': filename, 'department': department or loggedUser.getDepartment()},
                verify=VERIFY, timeout=TIMEOUT
            )
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            err = extractError(response, e)
            return f"Failed to delete MIWI file\n{err}"

        if not data.get("success"):
            err = extractError(response)
            return f"Failed to delete MIWI file\n{err}"

        return None
