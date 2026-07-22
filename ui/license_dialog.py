from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QApplication,
    QFrame,
)

from license import get_machine_id, activate_license
from ui.ui_polish import apply_dialog_readability


class LicenseDialog(QDialog):
    """Professional activation dialog for ANTU POS V3."""

    def __init__(self, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.activated = False
        self.machine_id = get_machine_id()

        self.setWindowTitle("Kích hoạt ANTU POS V3")
        self.setModal(True)
        self.setFixedSize(520, 420)
        self.build_ui()

    def build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(18)

        title = QLabel("🔐 KÍCH HOẠT ANTU POS V3")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: 800; color: #111827;")
        root.addWidget(title)

        subtitle = QLabel("Nhập key bản quyền để sử dụng phần mềm trên máy này")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #6B7280; font-size: 14px;")
        root.addWidget(subtitle)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background: white; border: 1px solid #E5E7EB; border-radius: 16px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        machine_label = QLabel("Machine ID")
        machine_label.setStyleSheet("font-weight: 700; color: #374151;")
        card_layout.addWidget(machine_label)

        row = QHBoxLayout()
        self.machine_input = QLineEdit(self.machine_id)
        self.machine_input.setReadOnly(True)
        self.machine_input.setStyleSheet(
            "QLineEdit { background: #F9FAFB; font-weight: 700; letter-spacing: 1px; }"
        )
        row.addWidget(self.machine_input)

        copy_btn = QPushButton("Copy")
        copy_btn.setObjectName("secondary")
        copy_btn.clicked.connect(self.copy_machine_id)
        row.addWidget(copy_btn)
        card_layout.addLayout(row)

        key_label = QLabel("Nhập key kích hoạt")
        key_label.setStyleSheet("font-weight: 700; color: #374151;")
        card_layout.addWidget(key_label)

        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Dán key vào đây...")
        self.key_input.setEchoMode(QLineEdit.Normal)
        self.key_input.returnPressed.connect(self.activate)
        card_layout.addWidget(self.key_input)

        note = QLabel(
            "Lưu ý: Machine ID được lưu cố định trong AppData, không đổi sau khi khởi động lại máy."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #6B7280; font-size: 12px;")
        card_layout.addWidget(note)

        root.addWidget(card)

        btns = QHBoxLayout()
        cancel_btn = QPushButton("Thoát")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        active_btn = QPushButton("✅ Kích hoạt")
        active_btn.clicked.connect(self.activate)
        btns.addWidget(active_btn)
        root.addLayout(btns)

    def copy_machine_id(self):
        QApplication.clipboard().setText(self.machine_id)
        QMessageBox.information(self, "Đã copy", "Đã copy Machine ID vào clipboard.")

    def activate(self):
        key = self.key_input.text().strip()

        if not key:
            QMessageBox.warning(self, "Thiếu key", "Vui lòng nhập key kích hoạt.")
            return

        status = activate_license(key)
        if status.valid:
            self.activated = True
            plan_names = {
                "MONTHLY": "1 tháng",
                "YEARLY": "1 năm",
                "LIFETIME": "vĩnh viễn",
            }
            plan = plan_names.get(status.plan, status.plan or "")
            extra = f"\nGói: {plan}"
            if status.expires_at:
                extra += f"\nHết hạn: {status.expires_at}"
            QMessageBox.information(self, "Thành công", "Kích hoạt phần mềm thành công." + extra)
            self.accept()
            return

        QMessageBox.critical(self, "Không hợp lệ", status.reason)
