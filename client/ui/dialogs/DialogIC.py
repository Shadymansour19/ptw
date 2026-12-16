"""IC (Isolation Certificate) create/view dialog.

Tabbed like DialogPTW (Basic Info / Isolation Items / P&ID / Wiring / PSIC, plus History
and PTW Linkage in readonly mode only): lets a requestor build a new IC or, in readonly
mode, view an already-submitted one, including its approval/isolation history and any
PTWs linked to it.
"""

from datetime import datetime
from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit,
                              QTextEdit, QLabel, QMessageBox,
                              QWidget, QPushButton, QInputDialog)
import qtawesome as qta

from models.User import UserRoles, UserDepartments
from models.PTW import PTW
from models.Isolation import IC
from ui.tables.TableIsolationItems import TableIsolationItems
from ui.tables.TableLinkedPTWs import TableLinkedPTWs
from ui.widgets.WidgetPidWiring import WidgetPidWiring
from ui.widgets.Timeline import Timeline, TimelineEntry
from ui.widgets.WidgetPSIC import WidgetPSIC
from GlobalData import globalData
from network.clientRequests import ClientRequests
from helper.i18n import t
from ui.widgets.RefreshOverlay import RefreshOverlay
from ui.dialogs.TabbedDialog import TabbedDialog
from ui.widgets.HBtnGroup import HBtnGroup


class DialogIC(TabbedDialog):
    """IC create/view dialog: Basic Info, Isolation Items, P&ID / Wiring, and PSIC tabs
    always shown, plus History and PTW Linkage tabs added only in readonly mode (a
    brand-new IC has neither approval history nor any linked PTW yet). There is no
    editable-existing-IC mode - an IC can only be created new or viewed read-only."""

    def displayNameForUsername(username: str):
        """Return username's display name, or username itself if unknown/blank.

        Called on the class itself (DialogIC.displayNameForUsername(...)), not on an
        instance, so no self is passed despite the lack of a @staticmethod decorator.
        """
        if not username:
            return ''
        user = globalData.allUsers.get(username)
        return user.getName() if user else username

    def displayNameForApproval(approval) -> str:
        """Return "<role> <name> (<department>)" for a USER approver, "<role> <name>"
        otherwise, or a translated deleted-user placeholder if the acting account no
        longer exists - the Arabic-aware equivalent of IC.Approval's own English-only
        __str__ (used only for Timeline rendering here, not shared with the PDF report
        path in ReportGenerator.py, so translating it doesn't affect reports)."""
        user = globalData.allUsers.get(approval.username)
        if user is None:
            return f"[{t('deleted user')}: {approval.username}]"
        if user.getRole() == UserRoles.USER:
            return f"{t(user.getRole())} {user.getName()} ({t(user.getDepartment())})"
        return f"{t(user.getRole())} {user.getName()}"

    def displayNameForApprover(approver) -> str:
        """Return the translated department name for a USER-role Approver with a
        department set, else the translated role name - the Arabic-aware equivalent
        of IC.Approver's own English-only __str__."""
        if approver.role == UserRoles.USER and approver.department:
            return t(approver.department)
        return t(approver.role)

    def __init__(self, parent, loggedUser, ic: IC, new: bool, readOnly: bool, title: str):
        """Build every tab's widgets and wire up their signals, then populate them from
        ic and apply the readOnly state. History/PTW Linkage tabs are only added when
        readOnly is True."""
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(1000, 800)
        self.setModal(True)
        self.loggedUser = loggedUser
        self.ic = ic
        self.new = new
        self.readonly = readOnly
        self._requestorUsername = self.loggedUser.getUsername() if new else ic.requestor

        self.tabBasicInfo = QWidget(self._stack)
        self.tabItems = TableIsolationItems(self._stack, ic.items, readOnly)
        self.tabPidWiring = QWidget(self._stack)
        self.tabPsic = WidgetPSIC(self._stack, readonly=readOnly, isNew=new)

        self.tabItems.setMinimumHeight(300)

        formBasicInfo = QFormLayout(self.tabBasicInfo)
        formBasicInfo.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        lytPidWiring = QVBoxLayout(self.tabPidWiring)
        lytPidWiring.setContentsMargins(0, 0, 0, 0)

        self.btnBasicInfo = self.addTab(t("Basic Info"), "mdi6.file-document-outline", self.tabBasicInfo)
        self.btnItems = self.addTab(t("Isolation Items"), "fa6s.unlock-keyhole", self.tabItems)
        self.btnPidWiring = self.addTab(t("P&&ID / Wiring"), "mdi6.pipe", self.tabPidWiring)
        self.btnPsic = self.addTab(t("PSIC"), "mdi6.shield-check", self.tabPsic)

        # History and PTW Linkage are only meaningful once there's something to show,
        # so both are only offered in readonly mode (a brand-new IC has
        # neither approvals nor any linked PTW yet).
        if readOnly:
            self.tabHistory = QWidget(self._stack)
            lytHistoryPanes = QHBoxLayout(self.tabHistory)
            self.btnHistory = self.addTab(t("History"), "fa6s.clock-rotate-left", self.tabHistory)

            self.tabLinkage = TableLinkedPTWs(
                self._stack, ic.linked_ptws,
                canUnlink=self.loggedUser.getRole() in (UserRoles.USER, UserRoles.ISSUING, UserRoles.COORDINATOR),
                # unlinkEnabled=self.ic.canUnlinkPTW,
                canLink=self.readonly and not self.ic.isWindingDown() and self.loggedUser.getRole() in (UserRoles.USER, UserRoles.ISSUING, UserRoles.COORDINATOR), 
            )
            self.tabLinkage.viewTriggered.connect(self._viewLinkedPTW)
            self.tabLinkage.unlinkTriggered.connect(self._unlinkPTW)
            self.tabLinkage.newLinkTriggered.connect(self._linkPTW)
            self.btnLinkage = self.addTab(t("PTW Linkage"), "mdi.link-variant", self.tabLinkage)

        self.boxId = QLineEdit()
        self.btnType = HBtnGroup(options=[type for type in IC.Types])
        self.boxRequestorDepartment = QLineEdit()
        self.boxExecutionDepartment = QComboBox()
        for dept in UserDepartments:
            self.boxExecutionDepartment.addItem(t(dept), dept.value)
        self.boxRequestor = QLineEdit()
        self.boxRequestTime = QLineEdit()
        self.btnLocation = HBtnGroup(options=[location for location in PTW.Locations])
        self.boxEquipment = QLineEdit()
        self.boxReason = QTextEdit()
        self.btnIsolateAsap = HBtnGroup(options=['No', 'Yes'])
        self.btnLongTerm = HBtnGroup(options=['No', 'Yes'])
        self.boxLongTermReason = QTextEdit()
        
        self.boxLongTermReason.setFixedHeight(self.boxLongTermReason.fontMetrics().lineSpacing() * 2 + 10)
        self.boxLongTermReason.setPlaceholderText(t("Reason for long term isolation"))
        self.btnLongTerm.selectionChanged.connect(lambda selectedOption: self.boxLongTermReason.setEnabled(selectedOption == 'Yes'))
        
        self.boxReason.setFixedHeight(self.boxReason.fontMetrics().lineSpacing() * 4 + 10)
        self.btnType.selectionChanged.connect(self._certTypeChanged)
        
        self.boxId.setReadOnly(True)
        self.boxRequestorDepartment.setReadOnly(True)
        self.boxRequestor.setReadOnly(True)
        self.boxRequestTime.setReadOnly(True)

        formBasicInfo.addRow(t("IC#:"), self.boxId)
        formBasicInfo.addRow(t("Requestor:"), self.boxRequestor)
        formBasicInfo.addRow(t("Request Time:"), self.boxRequestTime)
        formBasicInfo.addRow(t("Requestor Department:"), self.boxRequestorDepartment)
        formBasicInfo.addRow(t("Type:"), self.btnType)
        formBasicInfo.addRow(t("Execution Department:"), self.boxExecutionDepartment)
        formBasicInfo.addRow(t("Location:"), self.btnLocation)
        formBasicInfo.addRow(t("Equipment:"), self.boxEquipment)
        formBasicInfo.addRow(t("Reason:"), self.boxReason)
        formBasicInfo.addRow(t("Isolate ASAP (once approved):"), self.btnIsolateAsap)
        formBasicInfo.addRow(t("Long Term Isolation:"), self.btnLongTerm)
        formBasicInfo.addRow(t("Long Term Reason:"), self.boxLongTermReason)

        self.pidWiringWidget = WidgetPidWiring(self.tabPidWiring, self.loggedUser, ic, readOnly)
        lytPidWiring.addWidget(self.pidWiringWidget, stretch=1)
        self.pidDocsToBeUploaded = self.pidWiringWidget.docsToBeUploaded
        self.tabItems.itemsChanged.connect(self.onItemsChanged)

        # PSIC tab: see WidgetPSIC. Toggling it recolors the tab bar (see _certTypeChanged).
        self.tabPsic.toggledPSIC.connect(self._certTypeChanged)
        self._refreshPsicTagChoices()

        if readOnly:
            lytHistoryPanes.addWidget(self._buildApprovalTimelinePane(), stretch=1)
            lytHistoryPanes.addWidget(self._buildIsolationTimelinePane(), stretch=1)

        self._refreshOverlay = RefreshOverlay(self)
        self._populate()
        self._applyReadOnly()

        self.stackTabChanged()
        self._certTypeChanged()


    def onItemsChanged(self):
        self.pidWiringWidget.onItemsChanged()
        self._refreshPsicTagChoices()

    def _viewLinkedPTW(self, ptwId: int):
        """Handle TableLinkedPTWs.viewTriggered: look up ptwId (active or archived) and
        open it in a read-only DialogPTW, or warn if it can't be found."""
        ptw = globalData.allPTWs.get(ptwId) or globalData.archivedPTWs.get(ptwId)
        if ptw is None:
            QMessageBox.warning(self, t("PTW Not Found"), t("PTW #{0} could not be found (it may be archived).").format(ptwId))
            return
        from ui.dialogs.DialogPTW import DialogPTW
        self._refreshOverlay.showBusy()
        try:
            dlg = DialogPTW(self, self.loggedUser, ptw, None, False, True, f"View Mode - PTW# {ptw.id}")
        finally:
            self._refreshOverlay.hideBusy()
        dlg.exec()

    def _unlinkPTW(self, ptwId: int):
        """Handle TableLinkedPTWs.unlinkTriggered: after confirmation, request the server
        unlink ptwId from this IC, then close this dialog so the caller can reopen it with
        the updated linkage."""
        reply = QMessageBox.question(
            self, t("Unlink PTW"), t("Unlink PTW #{0} from this IC?").format(ptwId),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        def on_done(err, _):
            self._refreshOverlay.hideBusy()
            if err:
                QMessageBox.warning(self, t("Unlink Failed"), err)
                return
            QMessageBox.information(self, t("Unlinked"), t("PTW #{0} has been unlinked. Reopen this IC to see the updated linkage.").format(ptwId))
            self.reject()
        self._refreshOverlay.showBusy()
        ClientRequests.unlinkPTWFromIC(self.loggedUser, self.ic.id, str(ptwId), callback=on_done)

    def _linkPTW(self, ptwId: int):
        """Handle TableLinkedPTWs.newLinkTriggered: request the server link ptwId to this IC,
        then close this dialog so the caller can reopen it with the updated linkage."""
        def on_done(err, _):
            self._refreshOverlay.hideBusy()
            if err:
                QMessageBox.warning(self, t("Link Failed"), err)
                return
            QMessageBox.information(self, t("Linked"), t("PTW #{0} has been linked. Reopen this IC to see the updated linkage.").format(ptwId))
            self.reject()
        self._refreshOverlay.showBusy()
        ClientRequests.linkPTWToIC(self.loggedUser, self.ic.id, str(ptwId), callback=on_done)


    def _buildApprovalTimelinePane(self) -> QWidget:
        """Build the History tab's Approval Timeline pane: the initial request entry
        (green), one entry per recorded Approval (green if Approved, orange if Returned,
        including any comment), then one gray "Pending" entry per still-pending
        approver."""
        entries: list[TimelineEntry] = []
        if self.ic.requestor:
            text = f"<b>{t('Requested')}</b> {t('by')} {DialogIC.displayNameForUsername(self.ic.requestor)} {t('at')} {self.ic.requestor_timestamp}"
            entries.append(TimelineEntry(isHeader=False, state='requested', content=text))

        for approval in self.ic.approvals:
            text = f"<b>{t(approval.action)}</b> {t('by')} {DialogIC.displayNameForApproval(approval)} {t('at')} {approval.timestamp}"
            if approval.comment:
                text += f"<br><b>{t('Comment')}:</b> {approval.comment}"
            entries.append(TimelineEntry(isHeader=False, state=approval.action.lower(), content=text))

        for approver in self.ic.pendingApprovers():
            text = f"<b>{t('Pending')}</b> {DialogIC.displayNameForApprover(approver)}"
            entries.append(TimelineEntry(isHeader=False, state='pending', content=text))

        return Timeline('Approval', entries)

    def _isolationStageEntry(self, label: str, username: str, timestamp: str, state: str = None):
        """Build one Isolation Timeline entry: label plus who/when in doneColor (default
        green) if username is set, else a gray "Pending" placeholder."""
        if username:
            text = f"<b>{label}</b> {t('by')} {DialogIC.displayNameForUsername(username)}"
            if timestamp:
                text += f" {t('at')} {timestamp}"
        else:
            text = f"<b>{label}</b> — {t('Pending')}"
        if not state:
            state = 'approved' if username else 'pending'
        return TimelineEntry(isHeader=False, state=state, content=text)

    def _buildIsolationTimelinePane(self) -> QWidget:
        """Build the History tab's Isolation Timeline pane: fixed Isolate/De-isolate
        request-confirm-carried-out stage rows (shown gray/"Pending" until reached), plus
        Sanction-for-test and Re-isolate stage rows only once each has actually started
        (those two cycles are optional excursions that may never happen)."""
        ic = self.ic
        entries: list[TimelineEntry] = []

        # Isolate and De-isolate always happen — shown as fixed stages, gray/"Pending"
        # until reached. Sanction-for-test and Re-isolate are optional excursions that
        # may not happen at all, so each of their rows only appears once it's set.
        issuingLabel = f"{t('Isolate')} {t(ic.isolate_issuing_action)}" if ic.isolate_issuing_action else f"{t('Isolate')} {t('Confirmed')}"
        entries.append(TimelineEntry(isHeader=True, content='Isolation'))
        entries.append(self._isolationStageEntry(f"{t('Isolate')} {t('Requested')}", ic.isolate_requestor, ic.isolate_requestor_timestamp))
        entries.append(self._isolationStageEntry(issuingLabel, ic.isolate_issuing, ic.isolate_issuing_timestamp, state=(ic.isolate_issuing_action or '').lower()))
        entries.append(self._isolationStageEntry(f"{t('Isolate')} {t('Carried Out')}", ic.isolate_isolator, ic.isolate_isolator_timestamp))

        if ic.sanction_requestor:
            entries.append(TimelineEntry(isHeader=True, content='Sanction'))
            entries.append(self._isolationStageEntry(f"{t('Sanction')} {t('Requested')}", ic.sanction_requestor, ic.sanction_requestor_timestamp))
        if ic.sanction_issuing:
            entries.append(self._isolationStageEntry(f"{t('Sanction')} {t('Confirmed')}", ic.sanction_issuing, ic.sanction_issuing_timestamp))
        if ic.sanction_isolator:
            entries.append(self._isolationStageEntry(f"{t('Sanction')} {t('Carried Out')}", ic.sanction_isolator, ic.sanction_isolator_timestamp))

        if ic.reisolate_requestor:
            entries.append(TimelineEntry(isHeader=True, content='Re-isolation'))
            entries.append(self._isolationStageEntry(f"{t('Re-isolate')} {t('Requested')}", ic.reisolate_requestor, ic.reisolate_requestor_timestamp))
        if ic.reisolate_issuing:
            entries.append(self._isolationStageEntry(f"{t('Re-isolate')} {t('Confirmed')}", ic.reisolate_issuing, ic.reisolate_issuing_timestamp))
        if ic.reisolate_isolator:
            entries.append(self._isolationStageEntry(f"{t('Re-isolate')} {t('Carried Out')}", ic.reisolate_isolator, ic.reisolate_isolator_timestamp))

        entries.append(TimelineEntry(isHeader=True, content='De-isolation'))
        entries.append(self._isolationStageEntry(f"{t('De-isolate')} {t('Requested')}", ic.deisolate_requestor, ic.deisolate_requestor_timestamp))
        entries.append(self._isolationStageEntry(f"{t('De-isolate')} {t('Confirmed')}", ic.deisolate_issuing, ic.deisolate_issuing_timestamp, state=(ic.deisolate_issuing_action or '').lower()))
        entries.append(self._isolationStageEntry(f"{t('De-isolate')} {t('Carried Out')}", ic.deisolate_isolator, ic.deisolate_isolator_timestamp))

        return Timeline('Isolation', entries)

    def _certTypeChanged(self, _=None):
        """Handle the type combo's currentTextChanged signal and the PSIC checkbox's
        toggled signal: recolor the tab bar for the current type/PSIC combination, and
        for a Self-type IC, force the execution department to match the requestor's own
        department and lock it (any other type leaves it editable, unless readonly)."""
        isPsic = self.tabPsic.isPSIC()
        icType = self.btnType.getSelectedOption()
        color = IC.backgroundColorForType(icType, isPsic)
        self.setTabBarColor(color)

        if icType == IC.Types.SELF:
            idx = self.boxExecutionDepartment.findData(self.boxRequestorDepartment.text())
            if idx >= 0:
                self.boxExecutionDepartment.setCurrentIndex(idx)
                self.boxExecutionDepartment.setEnabled(False)
        else:
            self.boxExecutionDepartment.setEnabled(not self.readonly)

    def _populate(self):
        """Fill every Basic Info and PSIC field from self.ic (defaulting the requestor
        and execution departments to the logged-in user's own department when new)."""
        self.boxId.setText(str(self.ic.id) if self.ic.id else '')
        if self.ic.type:
            self.btnType.setSelectedOption(self.ic.type)
        self.boxRequestorDepartment.setText(self.ic.requestor_department or (self.loggedUser.getDepartment() if self.new else ''))
        executionDept = self.ic.execution_department or (self.loggedUser.getDepartment() if self.new else '')
        if executionDept:
            idx = self.boxExecutionDepartment.findData(executionDept)
            if idx >= 0:
                self.boxExecutionDepartment.setCurrentIndex(idx)
        self.boxRequestor.setText(DialogIC.displayNameForUsername(self._requestorUsername))
        self.boxRequestTime.setText(self.ic.requestor_timestamp or '')
        if self.ic.location:
            self.btnLocation.setSelectedOption(self.ic.location)
        self.boxEquipment.setText(self.ic.equipment or '')
        self.boxReason.setText(self.ic.reason or '')
        self.btnIsolateAsap.setSelectedOption('Yes' if self.ic.isolate_asap else 'No')
        self.btnLongTerm.setSelectedOption('Yes' if self.ic.long_term else 'No')
        self.boxLongTermReason.setText(self.ic.long_term_reason or '')
        self.boxLongTermReason.setEnabled(self.btnLongTerm.getSelectedOption() == 'Yes')

        self.tabPsic.updateData(
            isPSIC=self.ic.is_psic,
            reasons=self.ic.psic_reasons,
            moc_number=self.ic.psic_moc_number,
            system_description=self.ic.psic_system_description,
            isolation_method=self.ic.psic_isolation_method,
            control_measures=self.ic.psic_control_measures,
        )

    def _applyReadOnly(self):
        """Lock down every Basic Info field for viewing an existing IC (buttons disabled
        outright; text fields set read-only instead so their content still renders
        normally). The PSIC tab locks itself (see WidgetPSIC)."""
        self.btnType.setEnabled(not self.readonly)
        self.btnLocation.setEnabled(not self.readonly)
        self.boxEquipment.setReadOnly(self.readonly)
        self.boxReason.setReadOnly(self.readonly)
        self.btnIsolateAsap.setEnabled(not self.readonly)
        self.btnLongTerm.setEnabled(not self.readonly)
        self.boxLongTermReason.setReadOnly(self.readonly)
        if self.readonly:
            self.boxLongTermReason.setEnabled(self.btnLongTerm.getSelectedOption() == 'Yes')

    def _refreshPsicTagChoices(self):
        """Handle TableIsolationItems.itemsChanged: repopulate the PSIC tag combo from the
        current isolation items."""
        self.tabPsic.setTags([item.tag for item in self.tabItems.getItems()])

    def getIC(self):
        """Return the IC model this dialog is editing/viewing."""
        return self.ic

    def accept(self):
        """Handle Finish/Ok being pressed: in readonly mode just close the dialog;
        otherwise validate required fields (equipment, reason, long-term reason if
        checked, at least one isolation item), write the form's values back onto self.ic,
        stamp requestor/department fields when creating a new IC, and close."""
        if self.readonly:
            super().accept()
            return

        equipment = self.boxEquipment.text().strip()
        reason = self.boxReason.toPlainText().strip()
        long_term_reason = self.boxLongTermReason.toPlainText().strip()
        if not equipment:
            QMessageBox.warning(self, "Invalid Input", "Please enter the equipment.")
            return
        if not reason:
            QMessageBox.warning(self, "Invalid Input", "Please enter a reason for the isolation.")
            return
        if self.btnLongTerm.getSelectedOption() == 'Yes' and not long_term_reason:
            QMessageBox.warning(self, "Invalid Input", "Please enter a reason to isolate for long term")
            return
        if not self.tabItems.getItems():
            QMessageBox.warning(self, "Invalid Input", "Please add at least one isolation item.")
            return

        # No PSIC validation here: accept()'s body only ever runs in new mode (readonly
        # short-circuits above), where PSIC can't be set - Issuing sets is_psic and
        # Coordinator supplies its terms, both later, on the approval chain
        # (MainWindow.acceptIC / DialogDefinePsicTerms).
        executionDept = self.boxExecutionDepartment.currentData()
        if not executionDept:
            QMessageBox.warning(self, "Invalid Input", "Please select an execution department.")
            return
        if self.btnType.getSelectedOption() == IC.Types.SELF and executionDept != self.loggedUser.getDepartment():
            QMessageBox.warning(self, "Invalid Input", f"Self-isolation must be executed by your own department {self.loggedUser.getDepartment()}.")
            return

        self.ic.type = self.btnType.getSelectedOption()
        self.ic.location = self.btnLocation.getSelectedOption()
        self.ic.equipment = equipment
        self.ic.reason = reason
        self.ic.isolate_asap = (self.btnIsolateAsap.getSelectedOption() == 'Yes')
        self.ic.long_term = (self.btnLongTerm.getSelectedOption() == 'Yes')
        self.ic.long_term_reason = long_term_reason

        psic = self.tabPsic.getData()
        self.ic.is_psic = psic['is_psic']
        self.ic.psic_reasons = psic['reasons']
        self.ic.psic_moc_number = psic['moc_number']
        self.ic.psic_system_description = psic['system_description']
        self.ic.psic_isolation_method = psic['isolation_method']
        self.ic.psic_control_measures = psic['control_measures']

        if self.new:
            self.ic.requestor_department = self.loggedUser.getDepartment()
            self.ic.execution_department = executionDept
            self.ic.requestor = self.loggedUser.getUsername()
            self.ic.requestor_timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        super().accept()
