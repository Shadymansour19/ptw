"""Main window for the Admin role - full system access, user management only (no
PTW/IC tabs)."""

from collections import Counter
from functools import partial
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QDialog, QHBoxLayout, QMessageBox
import qtawesome as qta

from ui.dialogs.DialogUser import DialogUser
from GlobalData import globalData
from models.User import User
from models.Statistics import Statistics
from ui.windows.MainWindow import MainWindow
from ui.widgets.FloatingActionButton import FloatingActionButton
from helper.i18n import t


class AdminMainWindow(MainWindow):
    """Admin role window: full system access, but no PTW or IC tabs at all - just
    Users, Server Logs, and Backups. Overrides the home dashboard with a
    Users-by-Department donut instead of the base PTW donuts. The FAB
    adds new user(s), manually or via Excel import."""

    def __init__(self, loggedUser: User, themeManager):
        """Build the Admin window: wire up Users/Server Logs/Backups tabs and the add-user FAB."""
        super().__init__(loggedUser, themeManager)
        self.setWindowTitle(t("PTW (Permit To Work) - Admin Window"))

        self.setAvailableTabs(
            [
                [self.btnWelcome],
                [self.btnUsers, self.btnServerLogs, self.btnBackups],
            ],
            {
                'Users': [self.btnUsers, self.btnServerLogs, self.btnBackups],
                'View': [self.btnWelcome, *self._footerButtons()],
            },
        )


        self.addFloatingActionButton(self.themeManager.getThemedIcon('plus'))
        self.btnFAB.setToolTip(t("Add New User"))

        self.addFloatingSubAction(icon=self.themeManager.getThemedIcon('keyboard'), text=t("Type Manually"), callback=self._addUserManually)
        self.addFloatingSubAction(icon=self.themeManager.getThemedIcon('file-excel'), text=t("Import from Excel"), callback=self._addUsersFromExcel)


    def _addUserManually(self):
        newUser = User()
        dlg = DialogUser(self, False, True, self.loggedUser, newUser, t('New User'))
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.tabAllUsers.addUser(newUser)
    
    def _addUsersFromExcel(self):
        self.tabAllUsers.importUsersFromExcel()


    def buildHomePage(self):
        """Override the base PTW dashboard with a single Users-by-Department donut chart."""
        self.tabWelcome.clear()
        self._homeClickHandlers = {}
        self._homeUsersIdx = self.tabWelcome.addChart(Statistics(t("Users")))
        self._homeClickHandlers[self._homeUsersIdx] = (
            lambda seg: self._openUsersFilteredByDept(self._homeUsersDepts[seg])
        )
        self.updateHomeDashboard()

    # Class-level default so updateHomeDashboard() can be called before buildHomePage()
    # has created the chart: the base MainWindow.__init__ kicks off refreshGUI(), whose
    # server callback calls updateHomeDashboard() - normally after this __init__ has
    # finished, but a reply that lands while the busy overlay pumps the event loop can
    # arrive earlier. buildHomePage() repeats the update once the chart exists.
    _homeUsersIdx: int | None = None
    _homeUsersDepts: list[str] = []
    
    def updateHomeDashboard(self):
        """Recompute per-department user counts and refresh the home donut.
        No-op until buildHomePage() has created the chart."""
        if self._homeUsersIdx is None:
            return
        counts = Counter(u.getDepartment() for u in globalData.allUsers.values() if u.getDepartment())
        self._homeUsersDepts = sorted(counts)   # raw values; index matches the segment index
        stats = Statistics(t("Users"))
        for dept in self._homeUsersDepts:
            stats.setItemCount(t(dept), counts[dept])
        self.tabWelcome.setChartStatistics(self._homeUsersIdx, stats)
    

    def _openUsersFilteredByDept(self, dept: str):
        """Navigate to the Users tab and filter it down to the given department.

        Used as the click handler for a home-dashboard donut segment. `dept` stays
        the raw English value (from `getDepartment()`), matching `TableUsers`'s
        UserRole-backed filter values - only the segment's own displayed label is
        translated, above."""
        self.btnUsers.click()
        self.tabAllUsers.filterColumn('department', {dept})

    def refreshGUI(self, refreshArchivedPTWs: bool = False):
        """Reload users from the server and rebuild the Users table, dashboard, server
        logs, and backups panels.

        Args:
            refreshArchivedPTWs: Ignored - Admin has no PTW tabs.
        """
        def on_done(err, _):
            """Hide the busy overlay, then rebuild the Users table and dashboard, or
            report the error."""
            self._refreshOverlay.hideBusy()
            if err:
                QMessageBox.warning(self, t("Error"), t("Failed to refresh data:") + f" {err}")
                return

            self.tabAllUsers.clear()
            for user in globalData.allUsers.values():
                self.tabAllUsers.addUserToGUI(user)

            self.updateHomeDashboard()

            QApplication.beep()
            self.statusBar().showMessage(t("GUI refreshed successfully."), 2000)

        self._refreshOverlay.showBusy()
        globalData.refresh(self.loggedUser, None, refreshUsers=True, callback=on_done)
        self.tabServerLogs.refresh()
        self.tabBackups.refresh()
