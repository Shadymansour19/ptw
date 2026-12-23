"""Create/edit/view dialog for a user account, used by admins to manage other users."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QComboBox, QHBoxLayout, QDialogButtonBox, QMessageBox, QPushButton
import secrets

from models.User import User, SecuredUser, UserRoles, UserDepartments
from GlobalData import globalData
from helper.i18n import t
from ui.widgets.ValidatedLineEdit import ValidatedLineEdit
import re


class DialogUser(QDialog):
    """Create, edit, or view a user account: username, name, role, department, email, extension.

    For a new user a random password is generated and shown once. Username is
    only editable while creating; readonly mode disables all fields.
    """

    def __init__(self, parent, readonly: bool, isNew: bool, loggedUser: User, toEditUser: User | SecuredUser, label: str=""):
        """Build the form, prefilled from `toEditUser`, and wire up live username validation.

        Args:
            parent: Parent widget.
            readonly: If True, disable all editable fields (view-only mode).
            isNew: If True, show a generated password field and allow the username
                to be edited; otherwise the username field is disabled.
            loggedUser: The currently logged-in user performing this action.
            toEditUser: The user being created or edited; mutated in place on accept.
            label: Window title.
        """
        super().__init__(parent)
        self.setWindowTitle(t(label))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowMaximizeButtonHint & ~Qt.WindowType.WindowMinimizeButtonHint)

        self.loggedUser = loggedUser
        self.toEditUser = toEditUser
        self.isNew = isNew
        self.readonly = readonly

        lyt = QFormLayout()
        lyt.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        lyt.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.setLayout(lyt)

        self.btnFinish = QPushButton(t('Finish'))
        self.btnCancel = QPushButton(t('Cancel'))

        self.btnFinish.setProperty('iconName', 'check')
        self.btnCancel.setProperty('iconName', 'cancel')

        self.btnFinish.setProperty('class', 'primary')
        self.btnCancel.setProperty('class', 'danger')

        self.btnCancel.clicked.connect(self.reject)
        self.btnFinish.clicked.connect(self.collectData)

        self.txtUsername = ValidatedLineEdit(
            validatorFn=lambda username: (
                '' if username == self.toEditUser.getUsername() or username not in globalData.allUsers else
                'Username already exists.'
            )
        )
        self.txtPassword = QLineEdit()
        self.txtName = QLineEdit()
        self.txtRole = QComboBox()
        self.txtDepartment = QComboBox()
        self.txtEmail = ValidatedLineEdit(
            validatorFn=lambda email: (
                '' if bool(re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$").match(email)) else
                'Enter a valid email address (e.g., user@domain.com)'
            )
        )
        self.txtExt = ValidatedLineEdit(validatorFn=lambda ext: '' if ext.isdigit() else 'EXT must be a number')

        self._validatedFields: list[ValidatedLineEdit] = [self.txtUsername, self.txtEmail, self.txtExt]
        for field in self._validatedFields:
            field.validityChanged.connect(self.validateAll)
        self.txtEmail.setMinimumWidth(240)

        for role in UserRoles:
            self.txtRole.addItem(t(role), role.value)
        for dept in UserDepartments:
            self.txtDepartment.addItem(t(dept), dept.value)

        self.txtUsername.setText(self.toEditUser.getUsername())
        self.txtName.setText(self.toEditUser.getName())
        self.txtRole.setCurrentIndex(max(0, self.txtRole.findData(self.toEditUser.getRole())))
        self.txtDepartment.setCurrentIndex(max(0, self.txtDepartment.findData(self.toEditUser.getDepartment())))
        self.txtEmail.setText(self.toEditUser.getEmail())
        self.txtExt.setText(self.toEditUser.getExt())
        if isNew:
            password = secrets.token_urlsafe(12)
            self.txtPassword.setText(password)

        self.txtUsername.textChanged.connect(self.validateAll)
        self.txtUsername.setEnabled(isNew)
        self.txtPassword.setReadOnly(True)

        if readonly:
            self.txtUsername.setReadOnly(True)
            self.txtName.setReadOnly(True)
            self.txtRole.setEnabled(False)
            self.txtDepartment.setEnabled(False)
            self.txtEmail.setReadOnly(True)
            self.txtExt.setReadOnly(True)

        lytBtns = QHBoxLayout()
        lytBtns.setContentsMargins(8, 8, 8, 8)
        lytBtns.addStretch()
        lytBtns.addWidget(self.btnFinish, stretch=0)
        lytBtns.addWidget(self.btnCancel, stretch=0)

        lyt.addRow(t("Username:"), self.txtUsername)
        if isNew:
            lyt.addRow(t("Password:"), self.txtPassword)
        lyt.addRow(t("Name:"), self.txtName)
        lyt.addRow(t("Role:"), self.txtRole)
        lyt.addRow(t("Department:"), self.txtDepartment)
        lyt.addRow(t("Email:"), self.txtEmail)
        lyt.addRow(t("EXT:"), self.txtExt)
        lyt.addRow(lytBtns)

        self.adjustSize()
        self.validateAll()

    def validateAll(self, _=True) -> bool:
        """Enable/disable the finish button if any ValidatedLineEdit input is invalid.

        Triggered by any ValidatedLineEdit field's validityChanged signal, and once
        directly from __init__ to validate the initial value. A username unchanged 
        from the original (edit mode) is never considered a collision.
        """
        vld = all(field.isValid() for field in self._validatedFields)
        self.btnFinish.setEnabled(vld)
        return vld

    def collectData(self):
        """Copy the form fields onto `toEditUser` and accept, or show an error if invalid.

        Triggered by the OK button. In readonly mode just accepts. Otherwise
        validates that the username and name are non-empty, the username isn't
        already taken (new users only), and the generated password meets the
        minimum length (new users only), before calling accept().
        """
        if self.readonly:
            self.accept()
            return
        
        self.toEditUser.setUsername(self.txtUsername.text().strip())
        if self.isNew:
            self.toEditUser.setPassword(self.txtPassword.text().strip())
        self.toEditUser.setName(self.txtName.text().strip())
        self.toEditUser.setRole(self.txtRole.currentData())
        self.toEditUser.setDepartment(self.txtDepartment.currentData())
        self.toEditUser.setEmail(self.txtEmail.text().strip())
        self.toEditUser.setExt(self.txtExt.text().strip())

        if not self.toEditUser.getUsername():
            QMessageBox.critical(self, t("Error"), t("Username can't by empty!"))
        elif self.isNew and self.toEditUser.getUsername() in globalData.allUsers:
            QMessageBox.critical(self, t("Error"), t("Username already exists!"))
        elif self.isNew and len(self.toEditUser.getPassword()) < 6:
            QMessageBox.critical(self, t("Error"), t("Password must be at least 6 characters!"))
        elif not self.toEditUser.getName():
            QMessageBox.critical(self, t("Error"), t("Name can't be empty!"))
        else:
            self.accept()