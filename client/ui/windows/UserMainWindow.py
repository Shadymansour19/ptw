"""Main window for the User role - creates PTWs and requests run/hold/close on its
own permits."""

from functools import partial
from PyQt6.QtGui import QKeySequence, QShortcut
import qtawesome as qta

from GlobalData import globalData
from ui.windows.MainWindow import MainWindow
from helper.i18n import t
from ui.dialogs.DialogMIWI import DialogMIWI
from ui.dialogs.DialogUpload import UploadBatch
from network.clientRequests import ClientRequests


class UserMainWindow(MainWindow):
    """User (requestor) role window: the widest PTW tab set of any role, including the
    draft-only Registered tab and the full run/hold/close request lifecycle, plus a
    Requested-PTWs (tracking-only) and an Under Review (actionable) tab. Has the full
    IC lifecycle tabs except Under Review, which never gets populated for this role.
    The FAB creates a new PTW/IC."""

    def __init__(self, loggedUser):
        """Build the User window: wire PTW/IC tab options, sidebar/topbar, and the
        new-PTW/new-IC FAB"""
        super().__init__(loggedUser)
        self.setWindowTitle(t("PTW (Permit To Work) - User Window"))

        self.tabRegisteredPTWs.addOptions([self.optionViewPTW, self.optionEditPTW, self.optionRequestPTW, self.optionViewRequestorPTW, self.optionDltPTW, self.optionExportPTW])
        self.tabRequestedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabUnderReviewPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionAcceptPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabMeetingPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabReturnedPTWs.addOptions([self.optionViewPTW, self.optionEditPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionDltPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabApprovedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionRunRequestPTW, self.optionLinkICToPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabWaitingRunConfirmationPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionViewPerformingPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabRunningPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionViewPerformingPTW, self.optionRequestPTW, self.optionClsRequestPTW, self.optionHldRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabWaitingClsConfirmationPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionViewPerformingPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabWaitingHldConfirmationPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionViewPerformingPTW, self.viewHeldICsOption, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabHeldPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.viewHeldICsOption, self.optionRequestPTW, self.optionRunRequestPTW, self.optionPrintPTW, self.optionExportPTW])
        self.tabClosedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionArchivePTW, self.optionExportPTW])
        self.tabArchivedPTWs.addOptions([self.optionViewPTW, self.optionViewRequestorPTW, self.optionRequestPTW, self.optionPrintPTW, self.optionExportPTW])

        self.tabRequestedICs.addOptions([self.optionViewIC, self.optionPrintIC, self.optionLinkPTWToIC])
        self.tabApprovedICs.addOptions([self.optionViewIC, self.optionPrintIC, self.optionRequestIsolateIC, self.optionLinkPTWToIC])
        self.tabIsolateConfirmingICs.addOptions([self.optionViewIC, self.optionPrintIC, self.optionLinkPTWToIC])
        self.tabPendingICs.addOptions([self.optionViewIC, self.optionPrintIC, self.optionLinkPTWToIC])
        self.tabActiveICs.addOptions([self.optionViewIC, self.optionPrintIC, self.optionRequestDeisolateIC, self.optionLinkPTWToIC])
        self.tabDeisolateConfirmingICs.addOptions([self.optionViewIC, self.optionPrintIC])
        self.tabClosingICs.addOptions([self.optionViewIC, self.optionPrintIC])
        self.tabSanctionedICs.addOptions([self.optionViewIC, self.optionPrintIC])
        self.tabClosedICs.addOptions([self.optionViewIC, self.optionPrintIC])

        self.setAvailableTabs(
            [   # sidebar: curated, most-used tabs for a requestor
                [self.btnWelcome],
                [self.btnRequestedPTWs, self.btnMeetingPTWs, self.btnReturnedPTWs, self.btnApprovedPTWs],
                [self.btnRunningPTWs, self.btnHeldPTWs, self.btnClosedPTWs],
                [self.btnCertRequested, self.btnCertApproved, self.btnCertIsolateConfirming, self.btnCertPending,
                 self.btnCertActive, self.btnCertDeisolateConfirming, self.btnCertClosing, self.btnCertSanctioned, self.btnCertClosed],
            ],
            {   # topbar: full set
                'PTWs': [
                    self.btnRequestedPTWs, self.btnUnderReviewPTWs, self.btnMeetingPTWs, self.btnReturnedPTWs, self.btnApprovedPTWs,
                    None,
                    self.btnWaitingRunConfirmationPTWs, self.btnRunningPTWs, self.btnWaitingHldConfirmationPTWs,
                    self.btnHeldPTWs, self.btnWaitingClsConfirmationPTWs, self.btnClosedPTWs, 
                    None, 
                    self.btnArchivedPTWs,
                ],
                'ICs': [self.btnCertRequested, self.btnCertApproved, self.btnCertIsolateConfirming, self.btnCertPending,
                         self.btnCertActive, self.btnCertDeisolateConfirming, self.btnCertClosing, self.btnCertSanctioned, self.btnCertClosed],
                'View': [self.btnWelcome, *self._footerButtons()],
            },
        )

        self.addFloatingActionButton(iconName='plus')
        self.btnFAB.setToolTip(t("Request New PTW/IC"))

        self.addFloatingSubAction(iconName='request', text=t("New PTW"), callback=self.addPTWDialog)
        self.addFloatingSubAction(iconName='unlock-keyhole', text=t("New IC"), callback=self.tabRequestedICs.addNewICDialog)
        
        self.dlgMIWI = DialogMIWI()
        self.dlgMIWI.uploadRequest.connect(self.uploadMIWIs)
        self.addFloatingSubAction(iconName='upload', text=t("New MIWI"), callback=self.dlgMIWI.exec)

        
    def stackTabChanged(self):
        """lazily fetch archived PTWs the first time that tab is opened."""
        super().stackTabChanged()
        tab = self.stack.currentWidget()
        if tab == self.tabArchivedPTWs and not globalData.archivedPTWs:
            self.refreshArchivedPTWs()

    def refreshGUI(self, refreshArchivedPTWs: bool = False):
        """Reload PTW/user/IC data from the server and rebuild the PTW and IC tabs."""
        super().refreshPtwUserGUI(refreshArchivedPTWs=refreshArchivedPTWs)

    def uploadMIWIs(self, uploads: UploadBatch):
        errs: list[str] = []
        pending = len(uploads)
        if not pending:
            return
        
        def on_done(miwiName, err, _):
            """Handle one MIWI upload result; finish up after the last one."""
            nonlocal pending
            if err:
                errs.append(f"{miwiName}: {err}")
            else:
                globalData.allMIWIs.append(miwiName)
            pending -= 1
            if pending == 0:
                self.dlgMIWI.uploadFinished.emit(miwiName, err)

        for upload in uploads:
            path = upload[0]
            saveName = upload[1]
            ClientRequests.uploadMIWI(
                self.loggedUser, path, saveName,
                onProgress=partial(self.dlgMIWI.uploadProgress.emit, saveName),
                callback=partial(on_done, saveName))