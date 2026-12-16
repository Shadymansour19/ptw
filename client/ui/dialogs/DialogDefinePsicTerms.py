"""Coordinator's "Define PSIC Terms" dialog.

Shown as part of Coordinator *approving* a PSIC IC's own stage in its approval chain (see
MainWindow.acceptIC) - there is no separate "define terms" action outside the chain. Collects
the PSIC reasons, optional MOC number, and the three required description fields; the caller
(MainWindow.acceptIC) submits them together with the approval itself via
ClientRequests.updateApprovalIC(..., psic_terms=...).
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout,
                              QComboBox, QLineEdit, QTextEdit, QCheckBox, QLabel,
                              QMessageBox, QPushButton, QDialogButtonBox)
import qtawesome as qta

from models.Isolation import IC, PSIC_REASONS, PSIC_REASON_GRID_COLS, PSIC_TAG_SAMPLES
from ui.widgets.WidgetPSIC import WidgetPSIC
from helper.i18n import t


class DialogDefinePsicTerms(QDialog):
    """Plain (non-tabbed) dialog collecting a PSIC's required terms: at least one reason,
    an optional MOC number, and the three description fields (system to be isolated, method
    of isolation, control measure/mitigation) - the same fields `DialogIC`'s PSIC tab used to
    let the requestor fill in at creation, now filled in by Coordinator instead, as part of
    their own approval."""

    def __init__(self, parent, ic: IC):
        """Build the form, pre-filled from any PSIC fields already on `ic` (normally blank -
        nothing sets them before this point any more), with the same tag-autofill convenience
        `DialogIC`'s PSIC tab has."""
        super().__init__(parent)
        self.ic = ic
        self.setWindowTitle(t("Define PSIC Terms") + f" — IC #{ic.id}")
        self.setModal(True)

        self.widgetPsic = WidgetPSIC(parent=self, isNew=False, readonly=False)
        self.widgetPsic.updateData(
            isPSIC=ic.is_psic, 
            reasons=ic.psic_reasons, 
            moc_number=ic.psic_moc_number, 
            system_description=ic.psic_system_description, 
            isolation_method=ic.psic_isolation_method, 
            control_measures=ic.psic_control_measures, 
        )
        self.widgetPsic.boxIsPsic.setEnabled(False)
        self.widgetPsic.setTags([item.tag for item in ic.items])

        lyt = QVBoxLayout(self)
        lyt.addWidget(QLabel(t("Define the PSIC terms for IC #{0} - required before it can proceed to PDH/PGM/SOD/DFGM.").format(ic.id)))
        lyt.addWidget(self.widgetPsic, stretch=1)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lyt.addWidget(btns)

        self.setMinimumSize(800, 500)

    def accept(self):
        """Validate at least one reason and all three description fields are filled in before
        closing - same requirement `DialogIC.accept()` used to enforce at creation time."""
        if not any(btn.isChecked() for btn in self.widgetPsic.reasonCheckboxes.values()):
            QMessageBox.warning(self, "Invalid Input", "Please select at least one PSIC reason.")
            return
        if (
            not self.widgetPsic.boxSystemDescription.toPlainText().strip() or 
            not self.widgetPsic.boxIsolationMethod.toPlainText().strip() or 
            not self.widgetPsic.boxControlMeasures.toPlainText().strip()
        ):
            QMessageBox.warning(self, "Invalid Input", "Please fill in the system to be isolated, method of isolation, and control measure/mitigation for this PSIC.")
            return
        super().accept()

    def getTerms(self) -> dict:
        """Return the collected PSIC terms as a plain dict, ready to send as
        ClientRequests.updateApprovalIC's psic_terms argument."""
        return self.widgetPsic.getData()
