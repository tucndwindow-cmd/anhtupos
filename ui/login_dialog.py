from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from services.auth_service import login
from ui.ui_polish import apply_dialog_readability

SUPPORT_FACEBOOK_URL = "https://www.facebook.com/profile.php?id=100016915698305"


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        apply_dialog_readability(self)
        self.user = None
        self.setWindowTitle("Đăng nhập AN TU POS")
        self.resize(420, 350)
        self.setMinimumSize(420, 350)
        self.setStyleSheet("""
            QDialog { background: #F8FAFC; }
            QLabel#title { font-size: 24px; font-weight: 900; color: #0F172A; }
            QLabel#sub { color: #64748B; font-weight: 700; }
            QLineEdit { background: white; border: 1px solid #CBD5E1; border-radius: 10px; padding: 11px; min-height: 34px; font-size: 14px; }
            QPushButton { background: #2563EB; color: white; border: none; border-radius: 10px; padding: 12px; font-weight: 800; }
        """)
        apply_dialog_readability(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)

        title = QLabel("AN TU POS")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        sub = QLabel("Đăng nhập để sử dụng phần mềm")
        sub.setObjectName("sub")
        sub.setAlignment(Qt.AlignCenter)
        layout.addWidget(sub)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Tên đăng nhập")
        self.username.setText("admin")
        layout.addWidget(self.username)

        self.password = QLineEdit()
        self.password.setPlaceholderText("Mật khẩu")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self.try_login)
        layout.addWidget(self.password)

        btn = QPushButton("ĐĂNG NHẬP")
        btn.clicked.connect(self.try_login)
        layout.addWidget(btn)

        hint = QLabel("Lần đầu đăng nhập: admin / admin123 — phần mềm sẽ yêu cầu đổi mật khẩu")
        hint.setStyleSheet("color:#94A3B8;")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        hint.setMinimumHeight(42)
        layout.addWidget(hint)

        support = QLabel(
            '<a style="color:#2563EB;text-decoration:none;" '
            'href="' + SUPPORT_FACEBOOK_URL + '">Liên hệ hỗ trợ qua Facebook</a>'
        )
        support.setAlignment(Qt.AlignCenter)
        support.setOpenExternalLinks(True)
        support.setToolTip(SUPPORT_FACEBOOK_URL)
        support.setStyleSheet("font-size:12px;font-weight:700;")
        layout.addWidget(support)

    def try_login(self):
        user = login(self.username.text(), self.password.text())
        if not user:
            QMessageBox.warning(self, "Sai thông tin", "Tên đăng nhập hoặc mật khẩu không đúng.")
            return
        self.user = user
        self.accept()
