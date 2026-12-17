"""Main window for the HSE Engineer role - reviews PTWs from a safety perspective and manages
risk assessments."""

from PyQt6.QtGui import QKeySequence, QShortcut
import qtawesome as qta

from ui.windows.MainWindow import MainWindow
from helper.i18n import t


class HSEMainWindow(MainWindow):
    """HSE Engineer role window: Under Review/Meeting/Running PTW tabs (with safety-specific
    accept/request-edits options) plus a Risks tab for managing risk assessments. No IC
    tabs. The FAB opens the risk-assessment new-dialog."""

    def __init__(self, loggedUser, themeManager):
        """Build the HSE window: wire PTW tab options, sidebar/topbar, and the
        new-risk-assessment FAB."""
        super().__init__(loggedUser, themeManager)
        self.setWindowTitle(t("PTW (Permit To Work) - HSE Window"))

        self.tabUnderReviewPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestEditsPTW, self.optionAcceptPTW])
        self.tabMeetingPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestEditsPTW, self.optionAcceptPTW])
        self.tabRunningPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionViewPerformingPTW, self.optionPrintPTW])

        self.setAvailableTabs(
            [
                [self.btnWelcome],
                [self.btnUnderReviewPTWs, self.btnMeetingPTWs, self.btnRunningPTWs],
                [self.btnRisks],
            ],
            {
                'PTWs': [self.btnUnderReviewPTWs, self.btnMeetingPTWs, self.btnRunningPTWs],
                'Risks': [self.btnRisks],
                'View': [self.btnWelcome, *self._footerButtons()],
            },
        )

        self.addFloatingActionButton(self.themeManager.getThemedIcon('plus'))
        self.btnFAB.setToolTip(t("Add New Risk"))

    def btnFABHandler(self):
        """Open the new-risk-assessment dialog when the FAB is clicked."""
        self.tabRisks.addNewRiskAssessmentDialog()

    def refreshGUI(self, refreshArchivedPTWs: bool = False):
        """Reload PTW/user data from the server and rebuild the PTW tabs.

        Args:
            refreshArchivedPTWs: Ignored - HSE has no archived-PTWs tab.
        """
        super().refreshPtwUserGUI()
