from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox
)
from services.auth_service import (
    list_users, create_user, update_user, delete_user,
    ROLE_LABELS, ROLE_ADMIN, current_user
)
from ui.ui_polish import apply_dialog_readability
from ui.modern_components import fix_action_table


class UserDialog(QDialog):
    def __init__(self, parent=None, user=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.user = user or {}
        self.setWindowTitle("Tài khoản nhân viên")
        self.resize(460, 330)
        self.setStyleSheet("""
            QDialog { background:#F8FAFC; color:#0F172A; }
            QLabel { color:#0F172A; font-size:14px; font-weight:800; }
            QLineEdit,QComboBox {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #94A3B8; border-radius:10px;
                padding:10px; min-height:36px; font-size:14px;
            }
            QComboBox::drop-down { border-left:1px solid #CBD5E1; width:30px; }
            QPushButton {
                background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8;
                border-radius:10px; padding:10px 18px; min-width:110px;
                font-weight:900; font-size:14px;
            }
            QPushButton:hover { background:#1D4ED8; color:#FFFFFF; }
        """)
        apply_dialog_readability(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(14)
        title = QLabel("TÀI KHOẢN NHÂN VIÊN")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;margin-bottom:6px;")
        lay.addWidget(title)
        form = QFormLayout()
        form.setSpacing(14)
        lay.addLayout(form)

        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Để trống nếu không đổi mật khẩu")
        self.role = QComboBox()
        for key, label in ROLE_LABELS.items():
            self.role.addItem(label, key)

        form.addRow("Tên đăng nhập", self.username)
        form.addRow("Mật khẩu", self.password)
        form.addRow("Vai trò", self.role)

        self.username.setText(str(self.user.get("username", "") or ""))
        role = self.user.get("role", ROLE_ADMIN)
        idx = self.role.findData(role)
        if idx >= 0:
            self.role.setCurrentIndex(idx)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        apply_dialog_readability(self)

    def accept(self):
        if not self.username.text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập tên đăng nhập.")
            return
        if not self.user and not self.password.text():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập mật khẩu.")
            return
        super().accept()

    def data(self):
        return {
            "username": self.username.text().strip(),
            "password": self.password.text(),
            "role": self.role.currentData(),
        }


class StaffPage(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.setStyleSheet("""
            QWidget { background:#F4F7FB; color:#0F172A; }
            QLabel#title { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#subtitle, QLabel#sub { color:#64748B; font-size:13px; }
            QFrame#card, QFrame#addPanel, QFrame#panel {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:16px;
            }
            QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QDateEdit,QTextEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:11px; padding:9px 11px; min-height:34px; font-size:14px;
            }
            QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QDateEdit:focus,QTextEdit:focus {
                border:1px solid #2563EB;
            }
            QPushButton { border-radius:10px; padding:9px 14px; font-weight:900; min-height:36px; }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; }
            QPushButton#success { background:#10B981; color:#FFFFFF; }
            QPushButton#warning { background:#F59E0B; color:#FFFFFF; }
            QPushButton#danger { background:#FEE2E2; color:#B91C1C; border:1px solid #FECACA; }
            QPushButton#secondary { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
            QPushButton#secondary:hover { background:#F8FAFC; border-color:#94A3B8; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A; border:1px solid #E2E8F0;
                border-radius:14px; gridline-color:#EEF2F7;
                alternate-background-color:#FBFDFF;
                selection-background-color:#DBEAFE;
                selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#F8FAFC; color:#475569; padding:10px;
                border:none; border-bottom:1px solid #E2E8F0; font-weight:900;
            }
            QTableWidget::item { padding:6px; }
        """)
        self._build()
        self.refresh()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.addStretch()
        add = QPushButton("Thêm tài khoản")
        add.setObjectName("primary")
        add.clicked.connect(self.add_user)
        head.addWidget(add)
        lay.addLayout(head)

        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm tên đăng nhập...")
        self.search.returnPressed.connect(self.refresh)
        tools.addWidget(self.search, 1)
        btn = QPushButton("Tìm / Làm mới")
        btn.setObjectName("secondary")
        btn.clicked.connect(self.refresh)
        tools.addWidget(btn)
        lay.addLayout(tools)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID", "Tên đăng nhập", "Vai trò", "Thao tác"])
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 72)
        self.table.setColumnWidth(3, 210)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.verticalHeader().setMinimumSectionSize(60)
        self.table.setWordWrap(False)
        lay.addWidget(self.table, 1)

    def refresh(self):
        self.rows = list_users(self.search.text())
        self.table.setRowCount(0)
        for r, u in enumerate(self.rows):
            self.table.insertRow(r)
            vals = [u.get("id"), u.get("username"), ROLE_LABELS.get(u.get("role"), u.get("role"))]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(r, c, item)
            self.table.setCellWidget(r, 3, self.actions(u))

    def actions(self, user):
        box = QWidget()
        box.setStyleSheet("background:transparent;")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(8, 8, 8, 8)
        edit = QPushButton("Sửa")
        edit.setObjectName("secondary")
        edit.setFixedSize(72, 38)
        edit.clicked.connect(lambda: self.edit_user(user))
        delete = QPushButton("Xóa")
        delete.setObjectName("danger")
        delete.setFixedSize(72, 38)
        delete.clicked.connect(lambda: self.remove_user(user))
        lay.addStretch()
        lay.addWidget(edit)
        lay.addWidget(delete)
        lay.addStretch()
        return box

    def add_user(self):
        d = UserDialog(self)
        if d.exec() == QDialog.Accepted:
            try:
                data = d.data()
                create_user(data["username"], data["password"], data["role"])
                self.refresh()
                QMessageBox.information(self, "Thành công", "Đã thêm tài khoản.")
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def edit_user(self, user):
        d = UserDialog(self, user)
        if d.exec() == QDialog.Accepted:
            try:
                data = d.data()
                update_user(user["id"], data["username"], data["role"], data["password"])
                self.refresh()
                QMessageBox.information(self, "Thành công", "Đã cập nhật tài khoản.")
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def remove_user(self, user):
        if user.get("id") == current_user().id:
            QMessageBox.warning(self, "Không thể xóa", "Bạn không thể xóa chính tài khoản đang đăng nhập.")
            return
        ok = QMessageBox.question(self, "Xác nhận", f'Xóa tài khoản {user.get("username")} ?')
        if ok == QMessageBox.Yes:
            try:
                delete_user(user["id"])
                self.refresh()
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))
