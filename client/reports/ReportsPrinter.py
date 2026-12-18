"""Qt (QTextDocument) version of the PTW / IC / MOS / risk assessment reports.

Produces the same report format as `reports/PdfReports.py` (landscape-A4 permit and
certificate pages with the QR code, logos and "Page X of Y" in the left margin, the
diagonal "Printed @ ..." watermark, the same tables and signature blocks), but the
body is laid out as rich text in a `QTextDocument` and painted page by page with a
`QPainter`. Since everything is painted to a `QPrinter`, one report can be:

  * written to a PDF file          -> `ReportJob.toPdf(path)`
  * shown in a print preview       -> `ReportJob.preview(parent)`
  * sent to a physical printer     -> `ReportJob.printOut(parent)` (shows QPrintDialog)

Arabic needs no special handling here (unlike ReportLab): Qt shapes and reorders
bidirectional text itself, so the text is passed through as-is and only the paragraph
direction/alignment is set from `isRtlBase`.

Requires PyQt6.
"""

import html as _html
import os
import tempfile
from datetime import datetime

from PyQt6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PyQt6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QPageLayout,
                         QPageSize, QPainter, QPen, QTextDocument)
from PyQt6.QtPrintSupport import QPrintDialog, QPrintPreviewDialog, QPrinter

from GlobalData import globalData
from models.PTW import PTW, RiskAssessment
from models.Isolation import IC
from network.clientRequests import ClientRequests
from helper.utils import resource_path
from reports.ArabicText import isRtlBase
from reports.ReportHelpers import ReportHelpers

PT_PER_MM = 72.0 / 25.4
PT_PER_INCH = 72.0
BASE_FONT = "Helvetica, Arial, 'Noto Naskh Arabic'"

class ReportJob:
    """A report ready to be rendered: rich-text body + per-page decoration + page setup.
    The same job can be rendered any number of times to any QPrinter."""

    def __init__(self, html, orientation, marginsPt, decorate, filePrefix):
        """
        Args:
            html: report body (full HTML document string).
            orientation: QPageLayout.Orientation of the A4 page.
            marginsPt: (left, top, right, bottom) content margins in points.
            decorate: callable(painter, W, H, pageNo, total, scale) drawing the page
                decoration in device pixels (`scale` = pixels per point).
            filePrefix: prefix of the temp PDF file name.
        """
        self.html = html
        self.orientation = orientation
        self.margins = marginsPt
        self.decorate = decorate
        self.filePrefix = filePrefix

    def configure(self, printer: QPrinter):
        """Apply A4 + this report's orientation to a printer, drawing on the full page."""
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(self.orientation)
        printer.setFullPage(True)
        return printer

    def newPrinter(self) -> QPrinter:
        return self.configure(QPrinter(QPrinter.PrinterMode.HighResolution))

    def paint(self, printer: QPrinter) -> bool:
        """Render every page to `printer` (also the slot of QPrintPreviewDialog.paintRequested)."""
        printer.setFullPage(True)
        dpi = printer.resolution()
        s = dpi / PT_PER_INCH
        full = printer.pageLayout().fullRectPixels(dpi)
        W, H = float(full.width()), float(full.height())
        left, top, right, bottom = (m * s for m in self.margins)
        contentW, contentH = W - left - right, H - top - bottom

        doc = QTextDocument()
        doc.documentLayout().setPaintDevice(printer)
        doc.setDocumentMargin(0)
        doc.setHtml(self.html)
        doc.setPageSize(QSizeF(contentW, contentH))
        total = max(doc.pageCount(), 1)

        painter = QPainter(printer)
        if not painter.isActive():
            return False
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for page in range(total):
            if page:
                printer.newPage()
            painter.save()
            self.decorate(painter, W, H, page + 1, total, s)
            painter.restore()

            painter.save()
            painter.setClipRect(QRectF(left, top, contentW, contentH))
            painter.translate(left, top - page * contentH)
            doc.drawContents(painter, QRectF(0, page * contentH, contentW, contentH))
            painter.restore()
        painter.end()
        return True

    def toPdf(self, path: str) -> str:
        """Write the report to a PDF file and return its path."""
        printer = self.newPrinter()
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        self.paint(printer)
        return path

    def toTempPdf(self) -> str:
        """Write the report to a temp PDF file and return its path."""
        with tempfile.NamedTemporaryFile(delete=False, prefix=self.filePrefix, suffix='.pdf') as f:
            path = f.name
        return self.toPdf(path)

    def preview(self, parent=None, printer: QPrinter = None):
        """Show Qt's print preview dialog (which has its own Print / Page Setup buttons)."""
        printer = self.configure(printer) if printer else self.newPrinter()
        dialog = QPrintPreviewDialog(printer, parent)
        dialog.paintRequested.connect(self.paint)
        dialog.exec()

    def printOut(self, parent=None, printer: QPrinter = None, showDialog=True) -> bool:
        """Print the report. With `showDialog` (default) the QPrintDialog is shown first;
        returns False if the user cancelled."""
        printer = self.configure(printer) if printer else self.newPrinter()
        if showDialog:
            dialog = QPrintDialog(printer, parent)
            if not dialog.exec():
                return False
        return self.paint(printer)


# --------------------------------------------------------------------------- the reports

class ReportsPrinter:
    """Namespace of QTextDocument-based report builders. `build*Job` return a
    `ReportJob` (preview / print / save as you like); the other methods mirror the
    `PdfReports` API and deliver the job according to `output`."""

    SIDE_PANEL_MARGIN = 0.6 * PT_PER_INCH
    QR_WIDTH = 60 * PT_PER_MM
    LOGO_WIDTH = 40 * PT_PER_MM
    LABELS_WIDTH = 50 * PT_PER_MM

    # ---- text / painting helpers

    _fontState = {'loaded': False, 'signature': "Helvetica, Arial"}

    @staticmethod
    def _loadFonts():
        """Register the bundled Arabic and signature fonts with Qt, once. Sets the font
        family stack used for signature names (Satisfy, falling back to italic Helvetica)."""
        if ReportsPrinter._fontState['loaded']:
            return
        for rel in ('ui/assets/fonts/NotoNaskhArabic/NotoNaskhArabic-Regular.ttf',
                    'ui/assets/fonts/NotoNaskhArabic/NotoNaskhArabic-Bold.ttf'):
            QFontDatabase.addApplicationFont(resource_path(rel))
        fontId = QFontDatabase.addApplicationFont(resource_path('ui/assets/fonts/Satisfy/Satisfy-Regular.ttf'))
        if fontId != -1 and QFontDatabase.applicationFontFamilies(fontId):
            ReportsPrinter._fontState['signature'] = f"'{QFontDatabase.applicationFontFamilies(fontId)[0]}', 'Noto Naskh Arabic'"
        ReportsPrinter._fontState['loaded'] = True



    @staticmethod
    def _e(text) -> str:
        """HTML-escape text (keeping line breaks)."""
        return _html.escape('' if text is None else str(text)).replace('\n', '<br/>')


    @staticmethod
    def _p(text, size=16, bold=False, align='left', family=None, force=True, extra='') -> str:
        """A paragraph of plain text. Arabic-base text gets rtl direction and - if `force` -
        right alignment (the same rule as `PdfReports.arabicParagraph`)."""
        text = '' if text is None else str(text)
        rtl = isRtlBase(text)
        if rtl and force:
            align = 'right'
        style = f'margin:0px;font-size:{size}pt;'
        if bold:
            style += 'font-weight:bold;'
        if family:
            style += f'font-family:{family};'
        style += extra
        dirAttr = ' dir="rtl"' if rtl else ''
        return f'<p align="{align}"{dirAttr} style="{style}">{ReportsPrinter._e(text) or "&nbsp;"}</p>'


    @staticmethod
    def _title(text, pageBreak=False, size=24, align='left') -> str:
        """Section title, optionally starting a new page."""
        pb = 'page-break-before:always;' if pageBreak else ''
        return (f'<p align="{align}" style="margin-top:0px;margin-bottom:14px;margin-left:0px;margin-right:0px;'
                f'font-size:{size}pt;font-weight:bold;{pb}">{ReportsPrinter._e(text)}</p>')


    @staticmethod
    def _spacer(px=8) -> str:
        return f'<p style="margin:0px;font-size:{max(px // 2, 1)}pt;">&nbsp;</p>'


    @staticmethod
    def _rtlAttr(text) -> str:
        return ' dir="rtl"' if isRtlBase(str(text)) else ''


    @staticmethod
    def _bullets(items, size=16) -> str:
        """Bulleted list of plain-text lines, or '' if empty."""
        if not items:
            return ''
        lis = ''.join(
            f'<li{ReportsPrinter._rtlAttr(i)} style="font-size:{size}pt;">{ReportsPrinter._e(i)}</li>' for i in items)
        return f'<ul style="margin-top:0px;margin-bottom:0px;-qt-list-indent:1;">{lis}</ul>'


    @staticmethod
    def _kvTable(rows, labelPct) -> str:
        """Two-column label/value table with a shaded label column and a full grid."""
        out = ['<table width="100%" border="1" cellspacing="0" cellpadding="8" '
               'style="border-collapse:collapse;border-color:#000000;">']
        for label, value in rows:
            out.append(f'<tr><td width="{labelPct:.2f}%" bgcolor="#cccccc" valign="middle">{label}</td>'
                       f'<td valign="middle">{value}</td></tr>')
        out.append('</table>')
        return ''.join(out)


    @staticmethod
    def _sigTables(columns, chunkSize=3) -> str:
        """Signature blocks, `chunkSize` per row: (label, name, timestamp) or None for an
        empty padding slot. Same layout as the ReportLab version: label and name rows are
        underlined, the last (shorter) row's columns stretch over the full width."""
        out = []
        line = 'border-bottom:1px solid #000000;'
        for start in range(0, len(columns), chunkSize):
            chunk = columns[start:start + chunkSize]
            widthPct = 100.0 / len(chunk)
            rows = ['', '', '']
            for col in chunk:
                label, sig, ts = col if col is not None else ('', '', '')
                border = line if col is not None else ''
                rows[0] += (f'<td width="{widthPct:.2f}%" valign="middle" style="{border}">'
                            f'{ReportsPrinter._p(label, 13, True, "center", force=False)}</td>')
                rows[1] += (f'<td valign="middle" style="{border}">'
                            f'{ReportsPrinter._p(sig, 16, False, "center", ReportsPrinter._fontState["signature"], force=False)}</td>')
                rows[2] += f'<td valign="middle">{ReportsPrinter._p(ts, 12, False, "center", force=False)}</td>'
            out.append('<table width="100%" border="0" cellspacing="0" cellpadding="4">'
                       + ''.join(f'<tr>{r}</tr>' for r in rows) + '</table>' + ReportsPrinter._spacer(6))
        return ''.join(out)


    @staticmethod
    def _wrapHtml(body, size=16) -> str:
        return f'<html><body style="font-family:{BASE_FONT};font-size:{size}pt;">{body}</body></html>'



    @staticmethod
    def _watermark(p: QPainter, W, H, text, angle):
        """Diagonal translucent "Printed @ ..." text centered on the page."""
        p.save()
        font = QFont('Helvetica')
        font.setBold(True)
        font.setPointSizeF(50)
        p.setFont(font)
        p.setPen(QColor(0, 0, 0, 51))
        p.translate(W / 2.0, H / 2.0)
        p.rotate(-angle)  # ReportLab rotates counter-clockwise in a y-up system
        width = QFontMetricsF(font, p.device()).horizontalAdvance(text)
        p.drawText(QPointF(-width / 2.0, 0), text)
        p.restore()


    @staticmethod
    def _drawHtml(p: QPainter, html: str, rect: QRectF):
        """Draw rich text centered (vertically) inside rect, wrapped to rect's width."""
        doc = QTextDocument()
        doc.documentLayout().setPaintDevice(p.device())
        doc.setDocumentMargin(0)
        doc.setHtml(ReportsPrinter._wrapHtml(html))
        doc.setTextWidth(rect.width())
        p.save()
        p.translate(rect.left(), rect.top() + max((rect.height() - doc.size().height()) / 2.0, 0))
        doc.drawContents(p)
        p.restore()


    @staticmethod
    def _loadImage(rel) -> QImage:
        return QImage(resource_path(rel))


    @staticmethod
    def _sidePanelDecorator(qrPath, timestamp, margin, qrWidth, logoWidth):
        """Page decoration of the PTW/IC reports (all sizes in points): watermark, the two
        logos and the QR code in the left margin, "Page X of Y" under them."""
        logoTop = ReportsPrinter._loadImage('ui/assets/logos/rashpetco-logo.png')
        logoBottom = ReportsPrinter._loadImage('ui/assets/logos/burullus-logo.png')
        qrImage = QImage(qrPath)

        def decorate(p: QPainter, W, H, pageNo, total, s):
            Hpt = H / s
            ReportsPrinter._watermark(p, W, H, f'Printed @ {timestamp}', 35)
            x = (0.7 * margin + (qrWidth - logoWidth) / 2.0) * s
            # ReportLab positions by the bottom edge in a y-up system; convert to y-down.
            yTop = (Hpt - ((Hpt - logoWidth) / 2.0 + Hpt / 3.5) - logoWidth) * s
            yBottom = (Hpt - ((Hpt - logoWidth) / 2.0 - Hpt / 3.5) - logoWidth) * s
            p.drawImage(QRectF(x, yTop, logoWidth * s, logoWidth * s), logoTop)
            p.drawImage(QRectF(x, yBottom, logoWidth * s, logoWidth * s), logoBottom)
            p.drawImage(QRectF(0.7 * margin * s, (Hpt - qrWidth) / 2.0 * s, qrWidth * s, qrWidth * s), qrImage)

            font = QFont('Helvetica')
            font.setPointSizeF(14)
            p.setFont(font)
            p.setPen(QColor(0, 0, 0))
            centerX = (0.7 * margin + qrWidth / 2.0) * s
            p.drawText(QRectF(centerX - qrWidth * s / 2.0, (Hpt - margin - 24) * s, qrWidth * s, 30 * s),
                       (Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop).value, f'Page {pageNo} of {total}')

        return decorate


    @staticmethod
    def _headerDecorator(titleHtml, timestamp, logoWidth, sideFactor, xPt, widthPt, topPt, angle):
        """Page decoration of the MOS / risk reports: watermark plus a one-row header table
        (logo | title | logo) drawn at the top of every page (all sizes in points)."""
        logo1 = ReportsPrinter._loadImage('ui/assets/logos/rashpetco-logo.png')
        logo2 = ReportsPrinter._loadImage('ui/assets/logos/burullus-logo.png')

        def decorate(p: QPainter, W, H, pageNo, total, s):
            ReportsPrinter._watermark(p, W, H, f'Printed @ {timestamp}', angle)
            side = sideFactor * logoWidth * s
            x, y, w, h = xPt * s, topPt * s, widthPt * s, (logoWidth + 10) * s
            cells = [(x, side), (x + side, w - 2 * side), (x + w - side, side)]
            p.save()
            p.setPen(QPen(QColor(0, 0, 0), 1 * s))
            for cx, cw in cells:
                p.drawRect(QRectF(cx, y, cw, h))
            p.restore()
            for (cx, cw), img in ((cells[0], logo1), (cells[2], logo2)):
                p.drawImage(QRectF(cx + (cw - logoWidth * s) / 2.0, y + (h - logoWidth * s) / 2.0, logoWidth * s, logoWidth * s), img)
            cx, cw = cells[1]
            ReportsPrinter._drawHtml(p, titleHtml, QRectF(cx + 6 * s, y, cw - 12 * s, h))

        return decorate





    @staticmethod
    def _nameFor(username):
        """Display name for username, '' if falsy, raw username if unknown."""
        if not username:
            return ''
        return globalData.allUsers[username].getName() if username in globalData.allUsers else str(username)




    @staticmethod
    def _landscapeWidth() -> float:
        """Width of a landscape A4 page in points."""
        return 297 * PT_PER_MM

    # ---- builders

    @staticmethod
    def _sidePanelMargins():
        m = ReportsPrinter.SIDE_PANEL_MARGIN
        return (m + ReportsPrinter.QR_WIDTH, m * 0.7, m, m * 0.7)

    @staticmethod
    def _labelPct():
        m, qr = ReportsPrinter.SIDE_PANEL_MARGIN, ReportsPrinter.QR_WIDTH
        dataWidth = (ReportsPrinter._landscapeWidth() - 2 * m - qr)
        return ReportsPrinter.LABELS_WIDTH / dataWidth * 100.0

    @staticmethod
    def buildPtwJob(ptw: PTW, attachNames=()) -> ReportJob:
        """Landscape-A4 PTW permit: Summary, Additional Info, Method of Statement,
        Approvals and Running Confirmations (same content as `PdfReports.ptwReport`)."""
        ReportsPrinter._loadFonts()
        timestamp = datetime.now().strftime('%d-%m-%Y - %H:%M:%S')
        labelPct = ReportsPrinter._labelPct()

        basicInfo = [
            ['PTW#', str(ptw.id)],
            ['Type', str(ptw.type)],
            ['Print Time', timestamp],
            ['Status', ptw.runningStatusDisplay()],
            ['Request Date', str(ptw.request_date)],
            ['Department', str(ptw.department)],
            ['Requestor', ReportsPrinter._nameFor(ptw.requestor) if ptw.requestor in globalData.allUsers else 'None'],
            ['PA', ReportsPrinter._nameFor(ptw.getPerforming()) if ptw.getPerforming() in globalData.allUsers else 'None'],
            ['Location', str(ptw.location)],
            ['Equipment', str(ptw.equipment)],
            ['Area Class', str(ptw.area_class)],
            ['Description', str(ptw.description)],
        ]
        body = [ReportsPrinter._title('Summery:'),
                ReportsPrinter._kvTable([(ReportsPrinter._p(k, bold=True), ReportsPrinter._p(v)) for k, v in basicInfo], labelPct)]

        additional = [
            (ReportsPrinter._p('Tools', bold=True), ReportsPrinter._bullets(ptw.tools)),
            (ReportsPrinter._p('Hazards', bold=True), ReportsPrinter._bullets(ptw.hazards)),
            (ReportsPrinter._p('Controls', bold=True), ReportsPrinter._bullets(ptw.controls)),
        ]
        if ptw.miwi:
            additional.append((ReportsPrinter._p('MIWI', bold=True), ReportsPrinter._bullets([ptw.miwi])))
        if attachNames:
            additional.append((ReportsPrinter._p('Attachments', bold=True), ReportsPrinter._bullets(list(attachNames))))
        body += [ReportsPrinter._title('Additional Info:', pageBreak=True), ReportsPrinter._kvTable(additional, labelPct)]

        if ptw.mos:
            body += [ReportsPrinter._title('Method Of Statement:', pageBreak=True), ReportsPrinter._bullets(ptw.mos.split('\n'))]

        def lastApprovalFor(approver):
            match = None
            for approval in ptw.approvals:
                if approver.matchesRoleDept(*approval.roleDept()):
                    match = approval
            return match

        approvals = []
        for stage in ptw.requiredApprovers():
            for approver in stage:
                approval = lastApprovalFor(approver)
                if approval and approval.action == PTW.ApprovalActions.APPROVED:
                    approvalUser = globalData.allUsers.get(approval.username)
                    name = approvalUser.getName() if approvalUser else str(approval.username)
                    approvals.append((str(approver), name, approval.timestamp or ''))
                else:
                    approvals.append((str(approver), '', ''))
        while len(approvals) < 7:
            approvals.append(None)

        performing, issuing = ptw.getPerforming(), ptw.getIssuing()
        running = [
            ('PA', globalData.allUsers[performing].getName() if performing in globalData.allUsers else str(performing or ''), ptw.getPerformingTimestamp() or ''),
            ('IA', globalData.allUsers[issuing].getName() if issuing in globalData.allUsers else str(issuing or ''), ptw.getIssuingTimestamp() or ''),
        ]
        body += [ReportsPrinter._title('Approvals:', pageBreak=True), ReportsPrinter._sigTables(approvals), ReportsPrinter._spacer(10),
                 ReportsPrinter._title('Running Confirmations:'), ReportsPrinter._sigTables(running)]

        qrPath = ReportHelpers.makeQrWithLogo(ptw)
        decorate = ReportsPrinter._sidePanelDecorator(qrPath, timestamp, ReportsPrinter.SIDE_PANEL_MARGIN, ReportsPrinter.QR_WIDTH, ReportsPrinter.LOGO_WIDTH)
        return ReportJob(ReportsPrinter._wrapHtml(''.join(body)), QPageLayout.Orientation.Landscape,
                         ReportsPrinter._sidePanelMargins(), decorate, f'ptw-{ptw.id}-')

    @staticmethod
    def buildIcJob(ic: IC) -> ReportJob:
        """Landscape-A4 IC: Summary, Isolation Items, Linked PTWs, Approvals and the
        isolate / sanction / re-isolate / de-isolate signature sequences (same content
        as `PdfReports.icReport`)."""
        ReportsPrinter._loadFonts()
        timestamp = datetime.now().strftime('%d-%m-%Y - %H:%M:%S')
        labelPct = ReportsPrinter._labelPct()

        basicInfo = [
            ['IC#', str(ic.id)],
            ['Type', str(ic.type)],
            ['Print Time', timestamp],
            ['Status', str(ic.getStatus())],
            ['Request Date', str(ic.requestor_timestamp)],
            ['Requestor Dept', str(ic.requestor_department)],
            ['Execution Dept', str(ic.execution_department)],
            ['Requestor', ReportsPrinter._nameFor(ic.requestor)],
            ['Location', str(ic.location)],
            ['Equipment', str(ic.equipment)],
            ['Reason', str(ic.reason)],
            ['Long Term', (f'Yes - {ic.long_term_reason}' if ic.long_term_reason else 'Yes') if ic.long_term else 'No'],
        ]
        body = [ReportsPrinter._title('Summery:'),
                ReportsPrinter._kvTable([(ReportsPrinter._p(k, bold=True), ReportsPrinter._p(v)) for k, v in basicInfo], labelPct)]

        if ic.items:
            weights = [7, 16, 40, 11, 11, 11]
            headers = ['No.', 'Tag', 'Description', 'State', 'Lock#', 'Lock Box#']
            table = ['<table width="100%" border="1" cellspacing="0" cellpadding="6" style="border-collapse:collapse;border-color:#000000;">',
                     '<thead><tr>' + ''.join(
                         f'<td width="{w * 100.0 / sum(weights):.2f}%" bgcolor="#cccccc" valign="middle">{ReportsPrinter._p(h, bold=True, align="center")}</td>'
                         for h, w in zip(headers, weights)) + '</tr></thead>']
            for i, item in enumerate(ic.items, start=1):
                cells = [ReportsPrinter._p(i, align='center'), ReportsPrinter._p(item.tag or ''), ReportsPrinter._p(item.description or ''),
                         ReportsPrinter._p(item.state or '', align='center'),
                         ReportsPrinter._p(item.lock_num or '', align='center', force=False),
                         ReportsPrinter._p(item.lock_box_num or '', align='center', force=False)]
                table.append('<tr>' + ''.join(f'<td valign="middle">{c}</td>' for c in cells) + '</tr>')
            table.append('</table>')
            body += [ReportsPrinter._title('Isolation Items:', pageBreak=True), ''.join(table)]

        if ic.linked_ptws:
            body += [ReportsPrinter._title('Linked PTWs:', pageBreak=True), ReportsPrinter._bullets([f'PTW #{i}' for i in ic.linked_ptws])]

        def lastApprovalFor(approver):
            match = None
            for approval in ic.approvals:
                if approver.matchesRoleDept(*approval.roleDept()):
                    match = approval
            return match

        approvals = []
        for stage in ic.requiredApprovers():
            for approver in stage:
                approval = lastApprovalFor(approver)
                if approval and approval.action == IC.ApprovalActions.APPROVED:
                    approvals.append((str(approver), ReportsPrinter._nameFor(approval.username), approval.timestamp or ''))
                else:
                    approvals.append((str(approver), '', ''))
        while len(approvals) < 5:
            approvals.append(None)

        isolate = [
            ('Isolate Requested', ReportsPrinter._nameFor(ic.isolate_requestor), ic.isolate_requestor_timestamp or ''),
            (f'Isolate {ic.isolate_issuing_action}' if ic.isolate_issuing_action else 'Isolate Confirmed', ReportsPrinter._nameFor(ic.isolate_issuing), ic.isolate_issuing_timestamp or ''),
            ('Isolate Carried Out', ReportsPrinter._nameFor(ic.isolate_isolator), ic.isolate_isolator_timestamp or ''),
        ]
        sanction = [
            ('Sanction Requested', ReportsPrinter._nameFor(ic.sanction_requestor), ic.sanction_requestor_timestamp or ''),
            ('Sanction Confirmed', ReportsPrinter._nameFor(ic.sanction_issuing), ic.sanction_issuing_timestamp or ''),
            ('Sanction Carried Out', ReportsPrinter._nameFor(ic.sanction_isolator), ic.sanction_isolator_timestamp or ''),
        ]
        reisolate = [
            ('Re-isolate Requested', ReportsPrinter._nameFor(ic.reisolate_requestor), ic.reisolate_requestor_timestamp or ''),
            ('Re-isolate Confirmed', ReportsPrinter._nameFor(ic.reisolate_issuing), ic.reisolate_issuing_timestamp or ''),
            ('Re-isolate Carried Out', ReportsPrinter._nameFor(ic.reisolate_isolator), ic.reisolate_isolator_timestamp or ''),
        ]
        deisolate = [
            ('De-isolate Requested', ReportsPrinter._nameFor(ic.deisolate_requestor), ic.deisolate_requestor_timestamp or ''),
            (f'De-isolate {ic.deisolate_issuing_action}' if ic.deisolate_issuing_action else 'De-isolate Confirmed', ReportsPrinter._nameFor(ic.deisolate_issuing), ic.deisolate_issuing_timestamp or ''),
            ('De-isolate Carried Out', ReportsPrinter._nameFor(ic.deisolate_isolator), ic.deisolate_isolator_timestamp or ''),
        ]
        body += [ReportsPrinter._title('Approvals:', pageBreak=True), ReportsPrinter._sigTables(approvals),
                 ReportsPrinter._title('Isolation:', pageBreak=True), ReportsPrinter._sigTables(isolate), ReportsPrinter._spacer(10),
                 ReportsPrinter._title('Sanction for Test:'), ReportsPrinter._sigTables(sanction), ReportsPrinter._spacer(10),
                 ReportsPrinter._title('Re-isolation:'), ReportsPrinter._sigTables(reisolate), ReportsPrinter._spacer(10),
                 ReportsPrinter._title('De-isolation:'), ReportsPrinter._sigTables(deisolate)]

        qrPath = ReportHelpers.makeQrWithLogoIC(ic)
        decorate = ReportsPrinter._sidePanelDecorator(qrPath, timestamp, ReportsPrinter.SIDE_PANEL_MARGIN, ReportsPrinter.QR_WIDTH, ReportsPrinter.LOGO_WIDTH)
        return ReportJob(ReportsPrinter._wrapHtml(''.join(body)), QPageLayout.Orientation.Landscape,
                         ReportsPrinter._sidePanelMargins(), decorate, f'ic-{ic.id}-')

    @staticmethod
    def buildMosJob(mos: str, ptwId, ptwTitle) -> ReportJob:
        """Portrait-A4 Method of Statement: logo | "MOS for PTW# <id>" | logo header on
        every page, then the steps as a bulleted list. None if `mos` is empty."""
        if not mos:
            return None
        ReportsPrinter._loadFonts()
        timestamp = datetime.now().strftime('%d-%m-%Y - %H:%M:%S')
        logo, margin = 30 * PT_PER_MM, 0.8 * PT_PER_INCH
        pageW = 210 * PT_PER_MM

        titleHtml = ReportsPrinter._p(f'MOS for PTW# {ptwId}', 20, True, 'center', force=False) \
            + ReportsPrinter._p(ptwTitle, 20, True, 'center', force=False)
        decorate = ReportsPrinter._headerDecorator(titleHtml, timestamp, logo, 1.1, margin, pageW - 2 * margin, margin - 6, 55)
        body = ReportsPrinter._title('Method of Statement:', size=20, align='center') + ReportsPrinter._bullets(mos.split('\n'))
        return ReportJob(ReportsPrinter._wrapHtml(body), QPageLayout.Orientation.Portrait,
                         (margin, 1.5 * margin + logo, margin, margin), decorate, f'mos-{ptwId}-')

    @staticmethod
    def buildRiskJob(riskAssessment: RiskAssessment) -> ReportJob:
        """Landscape-A4 specific risk assessment table with a repeating two-row header
        and the logo | title | logo page header. None if there are no risks."""
        if not riskAssessment or not riskAssessment.risks:
            return None
        ReportsPrinter._loadFonts()
        timestamp = datetime.now().strftime('%d-%m-%Y - %H:%M:%S')
        logo, margin = 35 * PT_PER_MM, 0.35 * PT_PER_INCH
        pageW = ReportsPrinter._landscapeWidth()
        ptwId, title = riskAssessment.ptw_id, riskAssessment.title

        weights = [8, 30, 32, 4, 4, 9, 52, 5, 5, 10, 20]
        total = float(sum(weights))
        pct = [f'{w * 100 / total:.2f}%' for w in weights]

        def head(text):
            return ReportsPrinter._p(text, 14, True, 'center', force=False)

        def bulleted(text):
            lines = [l for l in (text or '').split('\n') if l.strip()]
            return ''.join(ReportsPrinter._p('• ' + l, 12, extra='margin-left:10px;text-indent:-10px;') for l in lines)

        def slr(text):
            t = text or ''
            return (t[:1] or ' '), (t[-1:] or ' '), t

        bg = ' bgcolor="#cccccc"'
        rows = ['<table width="100%" border="1" cellspacing="0" cellpadding="3" style="border-collapse:collapse;border-color:#000000;"><thead>',
                f'<tr><td rowspan="2" width="{pct[0]}"{bg} valign="middle">{head("No.")}</td>'
                f'<td rowspan="2" width="{pct[1]}"{bg} valign="middle">{head("Hazard")}</td>'
                f'<td rowspan="2" width="{pct[2]}"{bg} valign="middle">{head("Effect")}</td>'
                f'<td colspan="3"{bg} valign="middle">{head("Free Analysis")}</td>'
                f'<td rowspan="2" width="{pct[6]}"{bg} valign="middle">{head("Control")}</td>'
                f'<td colspan="3"{bg} valign="middle">{head("Controlled Analysis")}</td>'
                f'<td rowspan="2" width="{pct[10]}"{bg} valign="middle">{head("Evaluation")}</td></tr>',
                '<tr>' + ''.join(f'<td width="{pct[i]}"{bg} valign="middle">{head(t)}</td>'
                                 for i, t in ((3, 'S'), (4, 'L'), (5, 'Risk'), (7, 'S'), (8, 'L'), (9, 'Risk'))) + '</tr></thead>']
        for n, item in enumerate(riskAssessment.risks, start=1):
            sf, lf, rf = slr(item.free_analysis)
            sc, lc, rc = slr(item.ctrl_analysis)
            cells = [ReportsPrinter._p(n, 12, align='center'), bulleted(item.hazard), bulleted(item.effect),
                     ReportsPrinter._p(sf, 12, align='center'), ReportsPrinter._p(lf, 12, align='center'), ReportsPrinter._p(rf, 12, align='center'),
                     bulleted(item.ctrl),
                     ReportsPrinter._p(sc, 12, align='center'), ReportsPrinter._p(lc, 12, align='center'), ReportsPrinter._p(rc, 12, align='center'),
                     ReportsPrinter._p(item.eval, 12, align='center', force=False)]
            rows.append('<tr>' + ''.join(f'<td valign="middle">{c}</td>' for c in cells) + '</tr>')
        rows.append('</table>')

        titleHtml = ((ReportsPrinter._p(f'PTW#{ptwId} - Specific Risk Assessment', 20, True, 'center', force=False)) if ptwId else '') \
            + ReportsPrinter._p(title, 20, True, 'center', force=False)
        decorate = ReportsPrinter._headerDecorator(titleHtml, timestamp, logo, 1.2, 2 * margin, pageW - 4 * margin, margin - 6, 35)
        return ReportJob(ReportsPrinter._wrapHtml(''.join(rows), 12),
                         QPageLayout.Orientation.Landscape,
                         (2 * margin, 1.5 * margin + logo, 2 * margin, margin), decorate, f'risk-{ptwId}-')

    # ---- delivery

    @staticmethod
    def deliver(job: ReportJob, output='pdf', parent=None, printer: QPrinter = None):
        """Deliver a job: output='pdf' writes a temp PDF and opens it in the default
        viewer (returns its path), 'preview' shows the Qt print preview dialog,
        'print' shows the print dialog (or prints straight to `printer` if one is
        given without a dialog - use `job.printOut(showDialog=False)` for that)."""
        if job is None:
            return None
        if output == 'pdf':
            path = job.toTempPdf()
            ReportHelpers.openPDF(path)
            return path
        if output == 'preview':
            job.preview(parent, printer)
        elif output == 'print':
            job.printOut(parent, printer)
        else:
            raise ValueError(f"Unknown output '{output}' (expected 'pdf', 'preview' or 'print')")
        return None

    @staticmethod
    def ptwReport(loggedUser, ptw: PTW, output='pdf', parent=None, printer: QPrinter = None):
        """Qt version of `PdfReports.ptwReport`: builds the permit and delivers it
        according to `output` ('pdf' | 'preview' | 'print'), then opens the related
        documents (MIWI, risk assessment, attachments, required docs) in the default
        PDF viewer. Returns an error string if the MIWI couldn't be fetched, else None."""
        err, attachNames = ClientRequests.getPtwAttachmentNames(loggedUser, ptw.id)
        if err:
            attachNames = []
        ReportsPrinter.deliver(ReportsPrinter.buildPtwJob(ptw, attachNames), output, parent, printer)
        return ReportHelpers.openPtwRelatedDocuments(
            loggedUser, ptw, lambda risk: ReportsPrinter.riskAssessmentReport(risk))

    @staticmethod
    def icReport(loggedUser, ic: IC, output='pdf', parent=None, printer: QPrinter = None):
        """Qt version of `PdfReports.icReport`."""
        ReportsPrinter.deliver(ReportsPrinter.buildIcJob(ic), output, parent, printer)

    @staticmethod
    def MOSReport(mos: str, ptwId, ptwTitle, output='pdf', parent=None, printer: QPrinter = None):
        """Qt version of `PdfReports.MOSReport` (no-op if `mos` is empty)."""
        ReportsPrinter.deliver(ReportsPrinter.buildMosJob(mos, ptwId, ptwTitle), output, parent, printer)

    @staticmethod
    def riskAssessmentReport(riskAssessment: RiskAssessment = None, output='pdf', parent=None, printer: QPrinter = None):
        """Qt version of `PdfReports.riskAssessmentReport` (no-op if there are no risks)."""
        ReportsPrinter.deliver(ReportsPrinter.buildRiskJob(riskAssessment), output, parent, printer)


