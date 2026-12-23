"""Excel exports of PTW and IC lists.

Each export writes a styled openpyxl workbook (header row, one colored data row
per record, frozen header, auto-filter) to a temporary .xlsx file and opens it
with the OS's default handler.
"""

import tempfile
from datetime import datetime

from GlobalData import globalData
from models.PTW import PTW
from models.Isolation import IC
from ui.ThemeManager import ThemeManager
from reports.ArabicText import isRtlBase
from reports.ReportHelpers import ReportHelpers


class ExcelReports:
    """Namespace of Excel export routines, invoked directly on the class."""

    @staticmethod
    def _excelColor(color: str) -> str:
        """Convert HEX color (#RRGGBB or RRGGBB) to Excel ARGB format."""
        color = color.strip().lstrip('#').upper()

        if len(color) == 6:
            return f'FF{color}'

        if len(color) == 8:
            return color

        raise ValueError(f'Invalid HEX color: {color}')

    @staticmethod
    def _writeWorkbook(sheetTitle: str, headers: list, colWidths: list, records: list, filePrefix: str):
        """Build the workbook, save it to a temp .xlsx file and open it.

        Args:
            sheetTitle: worksheet name.
            headers: header row labels.
            colWidths: width of each column.
            records: list of (rowData, backgroundHex, foregroundHex), one per data row.
            filePrefix: prefix of the temp file name (a timestamp is appended).
        """
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheetTitle

        header_font = Font(bold=True, color='FFFFFF')
        header_fill = PatternFill(fill_type='solid', fgColor='2E4057')
        header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        thin = Side(style='thin', color='AAAAAA')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        for col_idx, (header, width) in enumerate(zip(headers, colWidths), start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = border
            ws.column_dimensions[cell.column_letter].width = width

        ws.row_dimensions[1].height = 28

        cell_align = Alignment(vertical='center', wrap_text=True)
        # Arabic cell values read right-to-left, so right-align just those cells rather
        # than the whole column - openpyxl/Excel already renders Arabic glyphs natively,
        # no font or bidi-reordering fix is needed here the way it is for the PDF reports.
        cell_align_rtl = Alignment(horizontal='right', vertical='center', wrap_text=True)

        for row_idx, (row_data, background, foreground) in enumerate(records, start=2):
            row_fill = PatternFill(fill_type='solid', fgColor=ExcelReports._excelColor(background))
            row_font = Font(color=ExcelReports._excelColor(foreground))
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = cell_align_rtl if isRtlBase(str(value)) else cell_align
                cell.border = border
                cell.fill = row_fill
                cell.font = row_font

        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions

        timestamp = datetime.now().strftime('%d-%m-%Y_%H-%M-%S')
        with tempfile.NamedTemporaryFile(delete=False, prefix=f'{filePrefix}-{timestamp}-', suffix='.xlsx') as f:
            wb.save(f.name)
        ReportHelpers.openFile(f.name)
        return f.name

    @staticmethod
    def exportPTWs(ptws: list[PTW]):
        """Export a list of PTWs to an Excel workbook and open it.

        Writes one worksheet 'PTWs' with a styled header row (PTW#, Type, Status
        via `runningStatusDisplay()`, Date, Department, Requestor, PA, Location,
        Area Class, Equipment, Description) and one data row per PTW, each row
        filled and colored using `ptw.backgroundColor()`/`ptw.foregroundColor()`.
        """
        headers = ['PTW#', 'Type', 'Status', 'Date', 'Department', 'Requestor', 'PA', 'Location', 'Area Class', 'Equipment', 'Description']
        col_widths = [8, 20, 15, 14, 18, 22, 22, 20, 12, 25, 50]

        records = []
        for ptw in ptws:
            requestor = globalData.allUsers[ptw.requestor].getName() if ptw.requestor in globalData.allUsers else str(ptw.requestor or '')
            performing = ptw.getPerforming()
            pa = globalData.allUsers[performing].getName() if performing in globalData.allUsers else str(performing or '')

            records.append((
                [
                    ptw.id,
                    str(ptw.type or ''),
                    ptw.runningStatusDisplay(),
                    str(ptw.request_date or ''),
                    str(ptw.department or ''),
                    requestor,
                    pa,
                    str(ptw.location or ''),
                    str(ptw.area_class or ''),
                    str(ptw.equipment or ''),
                    str(ptw.description or ''),
                ],
                ThemeManager.instance().getGeneralColorCode(ptw.backgroundColor()),
                ThemeManager.instance().getGeneralColorCode(ptw.foregroundColor()),
            ))

        return ExcelReports._writeWorkbook('PTWs', headers, col_widths, records, 'ptws-export')

    @staticmethod
    def exportICs(ics: list[IC]):
        """Export a list of ICs to an Excel workbook and open it.

        Writes one worksheet 'ICs' with a styled header row (IC#, Type, Status,
        L.T., Request Time, Location, Requestor, Requestor Department, Execution
        Department, Equipment, Reason) and one data row per IC, each row filled and
        colored using `ic.backgroundColor()`/`ic.foregroundColor()`.
        """
        headers = ['IC#', 'Type', 'Status', 'L.T.', 'Request Time', 'Location', 'Requestor', 'Requestor Department', 'Execution Department', 'Equipment', 'Reason']
        col_widths = [8, 15, 20, 10, 18, 18, 26, 20, 20, 20, 50]

        records = []
        for ic in ics:
            requestor = globalData.allUsers[ic.requestor].getName() if ic.requestor in globalData.allUsers else str(ic.requestor or '')

            records.append((
                [
                    ic.id,
                    str(ic.type or ''),
                    ic.getStatus(),
                    str(ic.long_term or ''),
                    str(ic.requestor_timestamp or ''),
                    str(ic.location or ''),
                    requestor,
                    str(ic.requestor_department or ''),
                    str(ic.execution_department or ''),
                    str(ic.equipment or ''),
                    str(ic.reason or ''),
                ],
                ThemeManager.isinstance().getGeneralColorCode(ic.backgroundColor()),
                ThemeManager.isinstance().getGeneralColorCode(ic.foregroundColor()),
            ))

        return ExcelReports._writeWorkbook('ICs', headers, col_widths, records, 'ics-export')
