from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWizard, QWizardPage, QVBoxLayout, QFormLayout, QLineEdit, QLabel,
    QComboBox, QCheckBox, QMessageBox
)

from services.print_service import list_windows_printers
from services.settings_service import complete_first_run_setup, load_settings


class FirstRunWizard(QWizard):
    """Thiết lập lần đầu, chỉ xuất hiện với database mẫu chưa cấu hình."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Thiết lập ANTU POS lần đầu")
        self.setMinimumSize(720, 520)
        self.setWizardStyle(QWizard.ModernStyle)
        self.setOption(QWizard.NoBackButtonOnStartPage, True)
        self.setOption(QWizard.NoCancelButton, False)
        self._build_pages()
        self.setStyleSheet("""
            QWizard { background:#F6F8FC; }
            QWizardPage { background:#FFFFFF; }
            QLabel { color:#1E293B; font-size:14px; }
            QLineEdit,QComboBox { min-height:38px; border:1px solid #CBD5E1;
                border-radius:9px; padding:6px 10px; background:#FFFFFF; color:#0F172A; }
            QLineEdit:focus,QComboBox:focus { border:1px solid #2563EB; }
            QPushButton { min-height:38px; min-width:105px; border-radius:9px;
                padding:6px 14px; font-weight:700; }
        """)

    def _intro_page(self):
        page = QWizardPage()
        page.setTitle("Chào mừng đến với ANTU POS")
        page.setSubTitle("Trình hướng dẫn sẽ cấu hình cửa hàng, máy in, sao lưu và tài khoản quản trị.")
        lay = QVBoxLayout(page)
        label = QLabel(
            "Quá trình này không kết nối Internet và không gửi dữ liệu ra ngoài. "
            "Bạn có thể thay đổi các thiết lập sau trong mục Cài đặt."
        )
        label.setWordWrap(True)
        lay.addWidget(label)
        lay.addStretch()
        return page

    def _store_page(self):
        page = QWizardPage()
        page.setTitle("Thông tin cửa hàng")
        page.setSubTitle("Thông tin này sẽ xuất hiện trên hóa đơn bán hàng.")
        form = QFormLayout(page)
        self.store_name = QLineEdit("AN TU POS")
        self.store_name.setPlaceholderText("Tên cửa hàng")
        self.address = QLineEdit()
        self.address.setPlaceholderText("Địa chỉ")
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("Số điện thoại")
        self.footer = QLineEdit("Cảm ơn quý khách!")
        form.addRow("Tên cửa hàng *", self.store_name)
        form.addRow("Địa chỉ", self.address)
        form.addRow("Số điện thoại", self.phone)
        form.addRow("Chân hóa đơn", self.footer)
        page.registerField("store_name*", self.store_name)
        return page

    def _printer_page(self):
        page = QWizardPage()
        page.setTitle("Máy in hóa đơn")
        page.setSubTitle("Có thể bỏ qua máy in và cấu hình lại sau.")
        form = QFormLayout(page)
        self.paper_size = QComboBox()
        self.paper_size.addItems(["80mm", "58mm"])
        self.printer_name = QComboBox()
        self.printer_name.setEditable(True)
        try:
            self.printer_name.addItems(list_windows_printers())
        except Exception:
            pass
        form.addRow("Khổ giấy", self.paper_size)
        form.addRow("Máy in Windows", self.printer_name)
        hint = QLabel("Nếu chưa có máy in, hãy để trống và tiếp tục.")
        hint.setWordWrap(True)
        form.addRow("", hint)
        return page

    def _backup_page(self):
        page = QWizardPage()
        page.setTitle("Sao lưu tự động")
        page.setSubTitle("ANTU POS nên tự tạo bản sao lưu định kỳ để bảo vệ dữ liệu.")
        form = QFormLayout(page)
        self.auto_backup = QCheckBox("Bật sao lưu tự động")
        self.auto_backup.setChecked(True)
        self.backup_time = QComboBox()
        self.backup_time.addItems(["5m", "10m", "15m", "30m", "1h", "3h", "6h", "12h"])
        self.backup_time.setCurrentText("10m")
        form.addRow("", self.auto_backup)
        form.addRow("Chu kỳ", self.backup_time)
        return page

    def _admin_page(self):
        page = QWizardPage()
        page.setTitle("Tài khoản quản trị")
        page.setSubTitle("Mật khẩu phải có ít nhất 8 ký tự và không được quá dễ đoán.")
        form = QFormLayout(page)
        self.admin_username = QLineEdit("admin")
        self.admin_password = QLineEdit()
        self.admin_password.setEchoMode(QLineEdit.Password)
        self.admin_confirm = QLineEdit()
        self.admin_confirm.setEchoMode(QLineEdit.Password)
        form.addRow("Tên đăng nhập *", self.admin_username)
        form.addRow("Mật khẩu *", self.admin_password)
        form.addRow("Xác nhận mật khẩu *", self.admin_confirm)
        page.registerField("admin_username*", self.admin_username)
        page.registerField("admin_password*", self.admin_password)
        page.registerField("admin_confirm*", self.admin_confirm)
        return page

    def _finish_page(self):
        page = QWizardPage()
        page.setTitle("Sẵn sàng sử dụng")
        page.setSubTitle("Nhấn Hoàn tất để lưu cấu hình và mở ANTU POS.")
        lay = QVBoxLayout(page)
        info = QLabel(
            "ANTU POS sẽ lưu cấu hình cửa hàng, thiết lập máy in, bật sao lưu "
            "và tạo tài khoản quản trị theo thông tin bạn vừa nhập."
        )
        info.setWordWrap(True)
        lay.addWidget(info)
        lay.addStretch()
        return page

    def _build_pages(self):
        for page in (
            self._intro_page(), self._store_page(), self._printer_page(),
            self._backup_page(), self._admin_page(), self._finish_page()
        ):
            self.addPage(page)

    def validateCurrentPage(self) -> bool:
        if self.currentPage() is self.page(4):
            password = self.admin_password.text()
            if password != self.admin_confirm.text():
                QMessageBox.warning(self, "Mật khẩu", "Mật khẩu xác nhận không khớp.")
                return False
        return super().validateCurrentPage()

    def accept(self):
        try:
            complete_first_run_setup({
                "store_name": self.store_name.text().strip(),
                "address": self.address.text().strip(),
                "phone": self.phone.text().strip(),
                "receipt_footer": self.footer.text().strip(),
                "receipt_paper_size": self.paper_size.currentText(),
                "receipt_printer_name": self.printer_name.currentText().strip(),
                "auto_backup": "True" if self.auto_backup.isChecked() else "False",
                "backup_time": self.backup_time.currentText(),
            }, self.admin_username.text().strip(), self.admin_password.text())
        except Exception as exc:
            QMessageBox.warning(self, "Không thể hoàn tất", str(exc))
            return
        super().accept()
