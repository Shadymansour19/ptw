"""Main window for the unauthenticated Guest role - create and view PTWs only, no ICs."""

from PyQt6.QtGui import QKeySequence, QShortcut
import qtawesome as qta

from ui.windows.MainWindow import MainWindow
from helper.i18n import t


class GuestMainWindow(MainWindow):
    """Guest role window: the only PTW tabs are Requested/Returned/Approved (each with
    a view/request/print/export option set), no IC tabs at all. The FAB 
    opens the new-PTW/IC dialog."""

    def __init__(self, loggedUser, themeManager):
        """Build the Guest window: wire PTW tab options, sidebar/topbar, and the
        new-PTW/IC FAB"""
        super().__init__(loggedUser, themeManager)
        self.setWindowTitle(t("PTW (Permit To Work) - Guest Window"))

        self.tabRequestedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabReturnedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabApprovedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])

        self.setAvailableTabs(
            [
                [self.btnWelcome],
                [self.btnRequestedPTWs, self.btnReturnedPTWs, self.btnApprovedPTWs],
            ],
            {
                'PTWs': [self.btnRequestedPTWs, self.btnReturnedPTWs, self.btnApprovedPTWs],
                'View': [self.btnWelcome, *self._footerButtons()],
            },
        )

        self.addFloatingActionButton(self.themeManager.getThemedIcon('plus'))
        self.btnFAB.setToolTip(t("Request New PTW/IC"))

        self.addFloatingSubAction(icon=self.themeManager.getThemedIcon('paper-plane'), text=t("New PTW"), callback=self.addPTWDialog)
        self.addFloatingSubAction(icon=self.themeManager.getThemedIcon('unlock-keyhole'), text=t("New IC"), callback=self.tabRequestedICs.addNewICDialog)

    def refreshGUI(self, refreshArchivedPTWs: bool = False):
        """Reload PTW/user data from the server and rebuild the PTW tabs.

        Args:
            refreshArchivedPTWs: Ignored - Guest has no archived-PTWs tab.
        """
        super().refreshPtwUserGUI()
