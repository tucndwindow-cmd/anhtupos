from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from PySide6.QtCore import Qt

from services.auth_service import change_password
from ui.ui_polish import apply_dialog_readability


class ChangePasswordDialog(QDialog):
    def __init__(self, user, *, required: bool = False, parent=None):
        super().__init__(parent)
        self.user = user
        self.required = required
        self.setWindowTitle("Đổi mật khẩu AN TU POS")
        self.setModal(True)
        self.resize(440, 360)
        apply_dialog_readability(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(12)

        title = QLabel("BẢO VỆ TÀI KHOẢN")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:22px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)

        text = "Bạn đang dùng mật khẩu mặc định. Hãy đổi mật khẩu trước khi tiếp tục." if required else "Nhập mật khẩu hiện tại và mật khẩu mới."
        info = QLabel(text)
        info.setWordWrap(True)
        info.setAlignment(Qt.AlignCenter)
        info.setStyleSheet("color:#475569;font-weight:650;")
        layout.addWidget(info)

        self.current = QLineEdit()
        self.current.setPlaceholderText("Mật khẩu hiện tại")
        self.current.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.current)

        self.new = QLineEdit()
        self.new.setPlaceholderText("Mật khẩu mới, ít nhất 8 ký tự")
        self.new.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.new)

        self.confirm = QLineEdit()
        self.confirm.setPlaceholderText("Nhập lại mật khẩu mới")
        self.confirm.setEchoMode(QLineEdit.Password)
        self.confirm.returnPressed.connect(self.save)
        layout.addWidget(self.confirm)

        btn = QPushButton("LƯU MẬT KHẨU MỚI")
        btn.clicked.connect(self.save)
        btn.setStyleSheet("background:#2563EB;color:white;border-radius:10px;padding:12px;font-weight:850;")
        layout.addWidget(btn)

    def reject(self):
        if self.required:
            QMessageBox.information(self, "Bắt buộc đổi mật khẩu", "Bạn cần đổi mật khẩu mặc định để tiếp tục sử dụng.")
            return
        super().reject()

    def save(self):
        if self.new.text() != self.confirm.text():
            QMessageBox.warning(self, "Chưa khớp", "Hai lần nhập mật khẩu mới chưa giống nhau.")
            return
        try:
            change_password(self.user.id, self.current.text(), self.new.text())
        except ValueError as exc:
            QMessageBox.warning(self, "Không thể đổi mật khẩu", str(exc))
            return
        QMessageBox.information(self, "Thành công", "Mật khẩu đã được đổi an toàn.")
        self.accept()
