"""PSIC (Protective System IC) editor/viewer widget, used as DialogIC's PSIC tab."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout, QComboBox, QLineEdit,
                              QTextEdit, QCheckBox, QLabel, QMessageBox, QWidget, QPushButton)
import qtawesome as qta

from models.Isolation import PSIC_REASONS, PSIC_REASON_GRID_COLS, PSIC_TAG_SAMPLES
from helper.i18n import t


class WidgetPSIC(QWidget):
    toggledPSIC = pyqtSignal(bool)

    def __init__(self, parent=None, readonly: bool = False, isNew: bool = False):
        super().__init__(parent)
        self.readonly = readonly
        self.isNew = isNew

        lyt = QVBoxLayout(self)

        # PSIC (Protective System IC) - any IC, regardless of type, can be flagged as one.
        # Nobody can set this at creation time: Issuing flags is_psic as part of approving their
        # own stage, and Coordinator's approval of the following stage supplies psic_reasons/moc/
        # the three description fields (see MainWindow.acceptIC and DialogDefinePsicTerms).
        # In new mode only a note is shown.
        newModeNote = QLabel(t("PSIC is set by Issuing during approval; Coordinator then defines its terms as part of their own approval."))
        newModeNote.setWordWrap(True)
        newModeNote.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.boxIsPsic = QCheckBox(t("Protective System IC (PSIC)"))
        self.boxIsPsic.setFont(QFont("Helvetica", 13, QFont.Weight.Bold))
        lytIsPsicRow = QHBoxLayout()
        lytIsPsicRow.addWidget(self.boxIsPsic, alignment=Qt.AlignmentFlag.AlignCenter)

        formOther = QFormLayout()
        formOther.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.boxMocNum = QLineEdit()
        self.boxMocNum.setPlaceholderText(t("MOC # (if applicable)"))
        self.comboTag = QComboBox()
        self.btnAutofill = QPushButton(qta.icon("mdi6.auto-fix"), t("Autofill from Tag"))
        self.btnAutofill.clicked.connect(self._autofillPsicFromTag)
        lytAutofill = QHBoxLayout()
        lytAutofill.addWidget(self.comboTag, stretch=1)
        lytAutofill.addWidget(self.btnAutofill)
        formOther.addRow(t("MOC Number:"), self.boxMocNum)
        formOther.addRow(t("Autofill from Tag:"), lytAutofill)

        lytReasons = QGridLayout()
        self.reasonCheckboxes: dict[str, QCheckBox] = {}
        for i, reason in enumerate(PSIC_REASONS):
            btn = QCheckBox(t(reason))
            self.reasonCheckboxes[reason] = btn
            lytReasons.addWidget(btn, i // PSIC_REASON_GRID_COLS, i % PSIC_REASON_GRID_COLS)


        lytPsicFields = QHBoxLayout()
        def addPsicFieldColumn(labelText: str) -> QTextEdit:
            col = QVBoxLayout()
            col.addWidget(QLabel(t(labelText)), 0, Qt.AlignmentFlag.AlignTop)
            box = QTextEdit()
            box.setMinimumHeight(box.fontMetrics().lineSpacing() * 6 + 10)
            box.setTabChangesFocus(True)
            col.addWidget(box, 1)
            lytPsicFields.addLayout(col)
            return box

        self.boxSystemDescription = addPsicFieldColumn("System to be Isolated:")
        self.boxIsolationMethod = addPsicFieldColumn("Method of Isolation:")
        self.boxControlMeasures = addPsicFieldColumn("Control Measure / Mitigation:")

        # Combo/button/checkbox controls have no "read-only" concept, so they're disabled
        # outright in readonly mode. Text fields use setReadOnly() and stay enabled whenever
        # PSIC is checked, so a PSIC's own data reads normally in view mode.
        self._comboWidgets = [self.comboTag, self.btnAutofill] + list(self.reasonCheckboxes.values())
        self._textWidgets = [
            self.boxMocNum, self.boxSystemDescription, self.boxIsolationMethod, self.boxControlMeasures,
        ]

        self.boxIsPsic.setEnabled(not readonly)
        for widget in self._textWidgets:
            widget.setReadOnly(readonly)

        self.boxIsPsic.toggled.connect(self._psicToggled)
        self.boxIsPsic.toggled.connect(self.toggledPSIC)
        self._psicToggled(self.boxIsPsic.isChecked())
        
        if isNew:
            lyt.addWidget(newModeNote)
        else:
            lyt.addLayout(lytIsPsicRow)
            lyt.addSpacing(20)
            lyt.addLayout(formOther)
            lyt.addSpacing(20)
            lyt.addWidget(QLabel(f"<b>{t('PSIC Reason(s)')}</b>"))
            lyt.addLayout(lytReasons)
            lyt.addSpacing(20)
            lyt.addLayout(lytPsicFields, stretch=1)

    def isPSIC(self) -> bool:
        return self.boxIsPsic.isChecked()

    def setPSIC(self, state: bool):
        self.boxIsPsic.setChecked(state)

    def updateData(self, isPSIC=False, reasons=None, moc_number='', system_description='',
                   isolation_method='', control_measures=''):
        """Fill every field; None values are treated as empty."""
        self.boxIsPsic.setChecked(bool(isPSIC))
        selected = set(reasons or [])
        for reason, btn in self.reasonCheckboxes.items():
            btn.setChecked(reason in selected)
        self.boxMocNum.setText(moc_number or '')
        self.boxSystemDescription.setText(system_description or '')
        self.boxIsolationMethod.setText(isolation_method or '')
        self.boxControlMeasures.setText(control_measures or '')

    def getData(self) -> dict:
        """Return the form values keyed by IC attribute name (empty defaults in new mode)."""
        return {
            'is_psic': self.isPSIC(),
            'psic_reasons': [reason for reason, btn in self.reasonCheckboxes.items() if btn.isChecked()],
            'psic_moc_number': self.boxMocNum.text().strip(),
            'psic_system_description': self.boxSystemDescription.toPlainText().strip(),
            'psic_isolation_method': self.boxIsolationMethod.toPlainText().strip(),
            'psic_control_measures': self.boxControlMeasures.toPlainText().strip(),
        }

    def setTags(self, tags: list):
        """Repopulate the tag combo, keeping the previous selection if it still exists."""
        currentTag = self.comboTag.currentText()
        self.comboTag.clear()
        self.comboTag.addItems(tags)
        idx = self.comboTag.findText(currentTag)
        if idx >= 0:
            self.comboTag.setCurrentIndex(idx)

    def _psicToggled(self, checked: bool):
        for widget in self._comboWidgets:
            widget.setEnabled(checked and not self.readonly)
        for widget in self._textWidgets:
            widget.setEnabled(checked)

    def _autofillPsicFromTag(self):
        """Fill the reasons and description fields from PSIC_TAG_SAMPLES for the selected tag."""
        tag = self.comboTag.currentText()
        if not tag:
            QMessageBox.information(self, t("No Tag Selected"), t("Add an isolation item first, then pick its tag to autofill from."))
            return
        sample = PSIC_TAG_SAMPLES.get(tag)
        if not sample:
            QMessageBox.information(self, t("No Sample Data"), t("No sample isolation data is defined yet for tag '{0}'. Please fill in the fields manually.").format(tag))
            return
        sampleReasons = set(sample.get('reasons', []))
        for reason, btn in self.reasonCheckboxes.items():
            btn.setChecked(reason in sampleReasons)
        self.boxSystemDescription.setText(sample['system_description'])
        self.boxIsolationMethod.setText(sample['isolation_method'])
        self.boxControlMeasures.setText(sample['control_measures'])
