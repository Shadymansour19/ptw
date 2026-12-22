"""Helpers shared by the report modules (PdfReports, PrintReports, ExcelReports).

QR-code generation for PTW/IC reports, opening generated files in the system's
default viewer, and everything that accompanies a PTW report (MIWI, attachments,
merged bundled required documents).
"""

import os
import platform
import subprocess
import tempfile
import webbrowser

import qrcode
from PIL import Image as PILImage
from pypdf import PdfWriter, PaperSize, Transformation
from pypdf.generic import RectangleObject

from GlobalData import globalData
from models.PTW import PTW
from models.Isolation import IC
from network.clientRequests import ClientRequests
from helper.utils import resource_path


class ReportHelpers:
    """Namespace of static helpers shared by the report modules."""

    @staticmethod
    def qrWithLogoFromRows(basicInfo: list, filePrefix: str):
        """Build a QR code encoding basicInfo, with the app logo composited over
        its center in a white rectangular badge, and save it to a temporary PNG.

        Args:
            basicInfo: list of [label, value] pairs, joined into 'label: value'
                lines to form the QR payload.
            filePrefix: prefix used for the temp file name.

        Returns:
            str: path to the generated PNG file.
        """
        data = '\n'.join([': '.join(row) for row in basicInfo])
        # ERROR_CORRECT_Q (more damage-resistant on a printed permit) is preferred, but a
        # long location/equipment/description combination can overflow even the largest
        # QR version at that level - fall back to the lower ERROR_CORRECT_L (more raw
        # capacity) and, as a last resort, truncate the payload (by encoded bytes, since
        # Arabic/other multi-byte text could otherwise still overflow even after a
        # naive character-count truncation) rather than let the whole report fail.
        for errorCorrection, payload in [
            (qrcode.constants.ERROR_CORRECT_Q, data),
            (qrcode.constants.ERROR_CORRECT_L, data),
            (qrcode.constants.ERROR_CORRECT_L, data.encode('utf-8')[:1400].decode('utf-8', errors='ignore')),
        ]:
            qr = qrcode.QRCode(error_correction=errorCorrection, box_size=20, border=2)
            qr.add_data(payload)
            try:
                qr.make(fit=True)
                break
            except qrcode.exceptions.DataOverflowError:
                continue
        qrImg = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        qr_w, qr_h = qrImg.size

        rawLogo = PILImage.open(resource_path("ui/assets/logos/qr-logo.png")).convert("RGB")
        module_size = qr.box_size
        logo = rawLogo.resize((int(15.5 * module_size), int(13.5 * module_size)), PILImage.LANCZOS)

        padding = module_size
        total_w, total_h = logo.width + 2 * padding, logo.height + 2 * padding
        bg = PILImage.new("RGB", (total_w, total_h), "white")
        bg.paste(logo, (padding, padding))
        qrImg.paste(bg, ((qr_w - total_w) // 2, (qr_h - total_h) // 2))
        with tempfile.NamedTemporaryFile(delete=False, prefix=f'qr-{filePrefix}-', suffix='.png') as qrFile:
            qrImg.save(qrFile.name)
            return qrFile.name

    @staticmethod
    def makeQrWithLogo(ptw: PTW):
        """Build the logo QR code encoding a PTW's basic info (id, type, status via
        `runningStatusDisplay()`, department, requestor, PA, location, equipment,
        description).

        Returns:
            str: path to the generated PNG file.
        """
        basicInfo = [
            ['PTW#', str(ptw.id)],
            ['Type', str(ptw.type)],
            ['Status', ptw.runningStatusDisplay()],
            ['Department', str(ptw.department)],
            ['Requestor', str(globalData.allUsers[ptw.requestor].getName()) if ptw.requestor in globalData.allUsers else 'None'],
            ['PA', str(globalData.allUsers[ptw.getPerforming()].getName()) if ptw.getPerforming() in globalData.allUsers else 'None'],
            ['Location', str(ptw.location)],
            ['Equipment', str(ptw.equipment)],
            ['Description', str(ptw.description)],
        ]
        return ReportHelpers.qrWithLogoFromRows(basicInfo, str(ptw.id))

    @staticmethod
    def makeQrWithLogoIC(ic: IC):
        """Build the logo QR code encoding an IC's basic info (id, type, status,
        requestor/execution department, requestor, location, equipment, reason).

        Returns:
            str: path to the generated PNG file.
        """
        basicInfo = [
            ['IC#', str(ic.id)],
            ['Type', str(ic.type)],
            ['Status', str(ic.getStatus())],
            ['Requestor Dept', str(ic.requestor_department)],
            ['Execution Dept', str(ic.execution_department)],
            ['Requestor', str(globalData.allUsers[ic.requestor].getName()) if ic.requestor in globalData.allUsers else 'None'],
            ['Location', str(ic.location)],
            ['Equipment', str(ic.equipment)],
            ['Reason', str(ic.reason)],
        ]
        return ReportHelpers.qrWithLogoFromRows(basicInfo, f'ic-{ic.id}')

    @staticmethod
    def openFile(filepath: str):
        """Open a file with the OS's default handler (used for the Excel exports)."""
        if platform.system() == 'Windows':
            os.startfile(filepath)
        elif platform.system() == 'Darwin':
            subprocess.call(['open', filepath])
        else:
            subprocess.call(['xdg-open', filepath])

    @staticmethod
    def openPDF(filepath: str, inApp : bool = True, parent=None, title: str = ''):
        """Open the given file in a new browser tab."""
        if inApp:
            from ui.dialogs.DialogPdfPreview import DialogPdfPreview
            from ui.dialogs.DialogPrintPreview import DialogPrintPreview
            dlg = DialogPrintPreview(parent, title or 'Preview')
            dlg.addPdf(filepath, title)
            dlg.exec()
            return
        else:
            webbrowser.open_new_tab(filepath)

    @staticmethod
    def requiredDocsPdf(ptw: PTW):
        """Merge the PTW's bundled required documents (`ptw.requiredDocsToPrint()`,
        resolved from reports/docs/) into a single temp PDF and return its path, or
        None if there is nothing to print.

        Every page is normalized to one uniform size and orientation - landscape A4.
        Portrait pages (e.g. the toolbox form) are first rotated with /Rotate 270,
        putting their content's top at the landscape page's left edge
        (the binding convention where turning the sheet clockwise makes it
        readable), then each page is uniformly scaled to fit A4 and centered on an
        exact-A4 page: the A3 toolbox form shrinks 1:1 (same aspect ratio), while
        the letter-size audit form keeps its proportions and just gains small
        margins."""
        requiredDocs = PdfWriter()
        for docKey in ptw.requiredDocsToPrint():
            docPath = resource_path(os.path.join('reports', 'docs', f'{docKey}.pdf'))
            if os.path.isfile(docPath):
                requiredDocs.append(docPath)
            else:
                print(f"Missing bundled required doc '{docKey}': {docPath}")
        if not len(requiredDocs.pages):
            return None

        A4_WIDTH, A4_HEIGHT = float(PaperSize.A4.height), float(PaperSize.A4.width)   # landscape
        for page in requiredDocs.pages:
            displayedWidth, displayedHeight = float(page.mediabox.width), float(page.mediabox.height)
            if page.rotation % 180:
                displayedWidth, displayedHeight = displayedHeight, displayedWidth
            if displayedHeight > displayedWidth:      # portrait -> rotate to landscape
                page.rotate(270)
            if page.rotation:
                page.transfer_rotation_to_content()
            srcWidth, srcHeight = float(page.mediabox.width), float(page.mediabox.height)
            scale = min(A4_WIDTH / srcWidth, A4_HEIGHT / srcHeight)
            page.scale_by(scale)
            page.add_transformation(Transformation().translate(
                (A4_WIDTH - srcWidth * scale) / 2,
                (A4_HEIGHT - srcHeight * scale) / 2,
            ))
            page.mediabox = RectangleObject([0, 0, A4_WIDTH, A4_HEIGHT])
            page.cropbox = RectangleObject([0, 0, A4_WIDTH, A4_HEIGHT])
        with tempfile.NamedTemporaryFile(delete=False, prefix=f'ptw-{ptw.id}-required-docs-', suffix='.pdf') as requiredDocsFile:
            requiredDocs.write(requiredDocsFile)
        return requiredDocsFile.name

    @staticmethod
    def openPtwRelatedDocuments(loggedUser, ptw: PTW, riskReportFn):
        """Fetch and open everything that accompanies a PTW report: its MIWI
        document, the PTW-specific risk assessment report, every uploaded
        attachment, and the merged bundled required documents.

        Args:
            loggedUser: user used to authorize the server fetches.
            ptw: the PTW being reported on.
            riskReportFn: callable taking a RiskAssessment (or None) that builds and
                opens the risk assessment report (e.g. `PdfReports.riskAssessmentReport`
                or `PrintReports.riskAssessmentReport`).

        Returns:
            An error string if the MIWI document couldn't be fetched, else None.
        """
        err, ptwSpecificRisk = ClientRequests.getPTWSpecificRiskAssessment(loggedUser, ptw.id)
        if err:
            ptwSpecificRisk = None

        if ptw.miwi:
            err, filepath = ClientRequests.getMIWI(loggedUser, ptw.miwi, department=ptw.department)
            if err:
                return err
            ReportHelpers.openPDF(filepath)

        riskReportFn(ptwSpecificRisk)

        err, attachs = ClientRequests.getPtwAttachmentNames(loggedUser, ptw.id)
        if err:
            attachs = []

        for attachment in attachs:
            err, filepath = ClientRequests.getPtwAttachment(loggedUser, ptw.id, attachment)
            if err:
                print(f"Failed to fetch attachment '{attachment}': {err}")
            else:
                ReportHelpers.openPDF(filepath)

        requiredDocsPath = ReportHelpers.requiredDocsPdf(ptw)
        if requiredDocsPath:
            ReportHelpers.openPDF(requiredDocsPath)

        return None
