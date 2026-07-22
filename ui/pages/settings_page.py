from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QFrame, QMessageBox, QFileDialog, QComboBox, QCheckBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QStackedWidget, QSizePolicy, QGridLayout, QScrollArea
)

from core.updater import check_for_update, get_update_config
from core.paths import LOG_DIR, APP_DATA_DIR, BACKUP_DIR
from core.system_diagnostics import build_diagnostic_report, export_diagnostic_report, startup_health_summary
from core.self_diagnostics import run_self_diagnostics, apply_safe_fix
from ui.update_dialog import UpdateDialog
from services.settings_service import (
    load_settings, update_settings, create_backup, restore_backup,
    list_backups, validate_backup_file, factory_reset,
)
from services.print_service import list_windows_printers, print_test_receipt, save_test_receipt_preview


UPDATE_DOWNLOAD_URL = "https://drive.google.com/drive/u/4/folders/1W2yfRNcUnrnAlNg0ksiKGb80_o4sLYuw"
SUPPORT_FACEBOOK_URL = "https://www.facebook.com/profile.php?id=100016915698305"


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.nav_buttons = []
        self.setObjectName("settingsPage")
        self.setStyleSheet("""
            QWidget#settingsPage { background:#F4F7FB; }
            QFrame#settingsNav { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; }
            QPushButton#settingsNavBtn {
                background:#FFFFFF; color:#334155; border:1px solid #E2E8F0; border-radius:10px;
                text-align:left; padding:0px 14px; font-weight:800; min-height:46px; max-height:46px;
            }
            QPushButton#settingsNavBtn:hover {
                background:#F8FAFC; color:#1D4ED8; border:1px solid #BFDBFE;
            }
            QPushButton#settingsNavBtn:pressed {
                background:#EFF6FF; color:#1D4ED8; border:1px solid #93C5FD;
            }
            QPushButton#settingsNavBtn[active="true"] {
                background:#2563EB; color:#FFFFFF; border:1px solid #2563EB; font-weight:900;
            }
            QFrame#panel { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; }
            QLabel#panelTitle { color:#0F172A; font-size:20px; font-weight:900; }
            QLabel#panelSub { color:#64748B; font-size:13px; }
            QLabel#fieldLabel { color:#334155; font-weight:800; }
            QLabel#hint { color:#64748B; }
            QLineEdit,QComboBox {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:10px; padding:9px 11px; min-height:36px; font-size:14px;
            }
            QLineEdit:focus,QComboBox:focus { border:1px solid #2563EB; }
            QCheckBox { color:#0F172A; spacing:8px; min-height:30px; font-weight:700; }
            QPushButton { border-radius:10px; padding:9px 15px; font-weight:800; min-height:36px; }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; }
            QPushButton#success { background:#10B981; color:#FFFFFF; }
            QPushButton#danger { background:#EF4444; color:#FFFFFF; }
            QPushButton#secondary { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
            QTableWidget { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px; }
            QHeaderView::section { background:#F8FAFC; color:#475569; padding:9px; border:none; font-weight:800; }
        """)
        self._build()
        self.load_data()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(16)

        nav = QFrame()
        nav.setObjectName("settingsNav")
        nav.setFixedWidth(232)
        nav_lay = QVBoxLayout(nav)
        nav_lay.setContentsMargins(14, 16, 14, 16)
        nav_lay.setSpacing(9)

        nav_title = QLabel("CÀI ĐẶT")
        nav_title.setStyleSheet("color:#0F172A;font-size:16px;font-weight:900;padding:2px 10px 8px 10px;")
        nav_lay.addWidget(nav_title)

        entries = [
            ("Cửa hàng", 0),
            ("Máy in hóa đơn", 1),
            ("Bảo mật", 2),
            ("Sao lưu dữ liệu", 3),
            ("Cập nhật", 4),
            ("Hỗ trợ kỹ thuật", 5),
            ("Chẩn đoán hệ thống", 6),
        ]
        for text, index in entries:
            btn = QPushButton(text)
            btn.setObjectName("settingsNavBtn")
            btn.setFixedHeight(46)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("active", index == 0)
            btn.setStyleSheet(self._settings_nav_style(index == 0))
            btn.clicked.connect(lambda checked=False, i=index: self.open_section(i))
            nav_lay.addWidget(btn)
            self.nav_buttons.append(btn)
        nav_lay.addStretch()

        version = QLabel("ANTU POS Professional\nSystem settings")
        version.setStyleSheet("color:#94A3B8;font-size:11px;padding:8px;")
        nav_lay.addWidget(version)
        root.addWidget(nav)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_store())
        self.stack.addWidget(self._build_receipt())
        self.stack.addWidget(self._build_security())
        self.stack.addWidget(self._build_backup())
        self.stack.addWidget(self._build_update())
        self.stack.addWidget(self._build_support())
        self.stack.addWidget(self._build_diagnostics_center())
        root.addWidget(self.stack, 1)

    def _panel(self, title, subtitle):
        panel = QFrame()
        panel.setObjectName("panel")
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("panelTitle")
        sub_lbl = QLabel(subtitle)
        sub_lbl.setObjectName("panelSub")
        sub_lbl.setWordWrap(True)
        lay.addWidget(title_lbl)
        lay.addWidget(sub_lbl)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color:#E2E8F0;max-height:1px;margin:5px 0 8px 0;")
        lay.addWidget(line)
        return panel

    def _field(self, layout, label, widget):
        lbl = QLabel(label)
        lbl.setObjectName("fieldLabel")
        layout.addWidget(lbl)
        layout.addWidget(widget)

    def _build_store(self):
        panel = self._panel("Thông tin cửa hàng", "Thông tin hiển thị trên hóa đơn và các chứng từ bán hàng.")
        lay = panel.layout()
        self.store_name = QLineEdit(); self.store_name.setPlaceholderText("Ví dụ: TỔNG KHO ANH TÚ")
        self.address = QLineEdit(); self.address.setPlaceholderText("Địa chỉ cửa hàng")
        self.phone = QLineEdit(); self.phone.setPlaceholderText("Số điện thoại")
        self.footer = QLineEdit(); self.footer.setPlaceholderText("Ví dụ: Cảm ơn quý khách và hẹn gặp lại!")
        for label, widget in [
            ("Tên cửa hàng", self.store_name), ("Địa chỉ", self.address),
            ("Số điện thoại", self.phone), ("Chân hóa đơn", self.footer)
        ]:
            self._field(lay, label, widget)
        lay.addStretch()
        row = QHBoxLayout(); row.addStretch()
        save = QPushButton("Lưu thay đổi"); save.setObjectName("primary"); save.clicked.connect(self.save)
        row.addWidget(save); lay.addLayout(row)
        return panel


    def _build_receipt(self):
        panel = self._panel("Máy in hóa đơn", "Cấu hình giấy nhiệt 58 mm / 80 mm, máy in, logo và QR chuyển khoản.")
        lay = panel.layout()
        self.paper_size = QComboBox(); self.paper_size.addItems(["80mm", "58mm"])
        self.printer_name = QComboBox(); self.printer_name.setEditable(True); self.printer_name.addItems(list_windows_printers())
        self.logo_path = QLineEdit(); self.logo_path.setPlaceholderText("Đường dẫn logo PNG/JPG - để trống nếu không in logo")
        self.qr_data = QLineEdit(); self.qr_data.setPlaceholderText("Nội dung QR hoặc link thanh toán/chuyển khoản")
        self.qr_caption = QLineEdit(); self.qr_caption.setPlaceholderText("Ví dụ: Quét mã để chuyển khoản")
        for label, widget in [("Khổ giấy nhiệt",self.paper_size),("Máy in Windows",self.printer_name),("Logo hóa đơn",self.logo_path),("Dữ liệu QR chuyển khoản",self.qr_data),("Chú thích dưới QR",self.qr_caption)]: self._field(lay,label,widget)
        hint=QLabel("Hóa đơn tự tăng chiều dài theo số sản phẩm; tên hàng dài tự xuống dòng và không bị cắt ở cuối hóa đơn."); hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        lay.addStretch(); row=QHBoxLayout()
        browse=QPushButton("Chọn logo"); browse.setObjectName("secondary"); browse.clicked.connect(self.choose_receipt_logo)
        preview=QPushButton("Xem trước"); preview.setObjectName("secondary"); preview.clicked.connect(self.preview_receipt)
        test=QPushButton("In thử"); test.setObjectName("secondary"); test.clicked.connect(self.test_receipt_print)
        save=QPushButton("Lưu cấu hình in"); save.setObjectName("primary"); save.clicked.connect(self.save)
        row.addWidget(browse); row.addWidget(preview); row.addWidget(test); row.addStretch(); row.addWidget(save); lay.addLayout(row)
        return panel

    def choose_receipt_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn logo hóa đơn", "", "Ảnh (*.png *.jpg *.jpeg *.bmp)")
        if path: self.logo_path.setText(path)

    def preview_receipt(self):
        self.save(show_message=False)
        try:
            path = save_test_receipt_preview()
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
                raise RuntimeError("Không thể mở ảnh xem trước hóa đơn.")
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi xem trước", str(exc))

    def test_receipt_print(self):
        self.save(show_message=False)
        try:
            print_test_receipt(); QMessageBox.information(self, "In thử", "Đã gửi hóa đơn thử tới máy in đã cấu hình.")
        except Exception as exc: QMessageBox.warning(self, "Lỗi in thử", str(exc))

    def _build_security(self):
        panel = self._panel("Bảo mật", "Thiết lập mật khẩu mở phần mềm và bảo vệ truy cập.")
        lay = panel.layout()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Để trống nếu không dùng mật khẩu đăng nhập")
        self._field(lay, "Mật khẩu mở phần mềm", self.password)
        hint = QLabel("Tài khoản nhân viên và phân quyền được quản lý riêng trong mục Nhân viên.")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        lay.addStretch()
        row=QHBoxLayout(); row.addStretch()
        save=QPushButton("Lưu bảo mật"); save.setObjectName("primary"); save.clicked.connect(self.save)
        row.addWidget(save); lay.addLayout(row)
        return panel

    def _build_backup(self):
        panel = self._panel("Sao lưu dữ liệu", "Bảo vệ dữ liệu bán hàng và khôi phục khi cần thiết.")
        lay = panel.layout()
        top = QHBoxLayout()
        self.auto_backup = QCheckBox("Bật sao lưu tự động")
        top.addWidget(self.auto_backup)
        top.addSpacing(18)
        top.addWidget(QLabel("Chu kỳ"))
        self.backup_time = QComboBox(); self.backup_time.addItems(["5m","10m","15m","30m","1h","3h","6h","12h"]); self.backup_time.setFixedWidth(130)
        top.addWidget(self.backup_time); top.addStretch()
        lay.addLayout(top)

        actions = QHBoxLayout()
        backup_btn=QPushButton("Tạo backup ngay"); backup_btn.setObjectName("success"); backup_btn.clicked.connect(self.create_backup_now)
        export_btn=QPushButton("Xuất backup"); export_btn.setObjectName("secondary"); export_btn.clicked.connect(self.export_backup_to_file)
        restore_btn=QPushButton("Khôi phục backup"); restore_btn.setObjectName("secondary"); restore_btn.clicked.connect(self.restore_from_file)
        actions.addWidget(backup_btn); actions.addWidget(export_btn); actions.addWidget(restore_btn); actions.addStretch()
        lay.addLayout(actions)

        self.backup_table = QTableWidget(0, 6)
        self.backup_table.setHorizontalHeaderLabels(["Tên file","Thời gian","Dung lượng","Trạng thái","Lý do","Đường dẫn"])
        header = self.backup_table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        self.backup_table.setColumnWidth(1, 160)
        self.backup_table.setColumnWidth(2, 110)
        self.backup_table.setColumnWidth(3, 110)
        self.backup_table.setAlternatingRowColors(True)
        self.backup_table.verticalHeader().setVisible(False)
        self.backup_table.verticalHeader().setDefaultSectionSize(52)
        self.backup_table.verticalHeader().setMinimumSectionSize(52)
        self.backup_table.setMinimumHeight(260)
        lay.addWidget(self.backup_table, 1)

        bottom=QHBoxLayout()
        refresh=QPushButton("Làm mới"); refresh.setObjectName("secondary"); refresh.clicked.connect(self.render_backups)
        save=QPushButton("Lưu cấu hình sao lưu"); save.setObjectName("primary"); save.clicked.connect(self.save)
        bottom.addWidget(refresh); bottom.addStretch(); bottom.addWidget(save)
        lay.addLayout(bottom)
        return panel

    def _build_update(self):
        panel = self._panel(
            "Cập nhật phần mềm",
            "Mở trang tải bản cập nhật chính thức hoặc kiểm tra hệ thống cập nhật tự động khi đã được cấu hình.",
        )
        lay = panel.layout()

        download_box = QFrame()
        download_box.setStyleSheet(
            "background:#EFF6FF;border:1px solid #BFDBFE;border-radius:12px;"
        )
        download_lay = QVBoxLayout(download_box)
        download_lay.setContentsMargins(18, 16, 18, 16)
        download_lay.setSpacing(9)

        download_title = QLabel("Trang tải bản cập nhật")
        download_title.setStyleSheet(
            "color:#1E3A8A;font-size:14px;font-weight:900;border:none;"
        )
        download_hint = QLabel(
            "Bấm nút bên dưới để mở thư mục Google Drive chứa bộ cài AN TU POS mới nhất."
        )
        download_hint.setObjectName("hint")
        download_hint.setWordWrap(True)

        download_url = QLabel(UPDATE_DOWNLOAD_URL)
        download_url.setTextInteractionFlags(Qt.TextSelectableByMouse)
        download_url.setWordWrap(True)
        download_url.setStyleSheet(
            "color:#2563EB;font-size:12px;font-weight:700;border:none;"
        )

        open_update_btn = QPushButton("Mở trang tải bản cập nhật")
        open_update_btn.setObjectName("primary")
        open_update_btn.setMinimumWidth(240)
        open_update_btn.setMinimumHeight(42)
        open_update_btn.setCursor(Qt.PointingHandCursor)
        open_update_btn.setStyleSheet("""
            QPushButton {
                background:#2563EB;
                color:#FFFFFF;
                border:1px solid #1D4ED8;
                border-radius:10px;
                padding:10px 18px;
                font-size:13px;
                font-weight:900;
            }
            QPushButton:hover {
                background:#1D4ED8;
                color:#FFFFFF;
                border-color:#1E40AF;
            }
            QPushButton:pressed {
                background:#1E40AF;
                color:#FFFFFF;
            }
            QPushButton:disabled {
                background:#DBEAFE;
                color:#1E3A8A;
                border-color:#93C5FD;
            }
        """)
        open_update_btn.clicked.connect(self.open_update_download_page)

        download_lay.addWidget(download_title)
        download_lay.addWidget(download_hint)
        download_lay.addWidget(download_url)
        download_lay.addWidget(open_update_btn, alignment=Qt.AlignLeft)
        lay.addWidget(download_box)

        status_box = QFrame()
        status_box.setStyleSheet(
            "background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;"
        )
        status_lay = QVBoxLayout(status_box)
        status_lay.setContentsMargins(18, 16, 18, 16)
        self.update_status = QLabel(
            "Tự động cập nhật chỉ hoạt động khi update_config.json có manifest hợp lệ."
        )
        self.update_status.setObjectName("hint")
        self.update_status.setWordWrap(True)
        status_lay.addWidget(self.update_status)
        lay.addWidget(status_box)

        lay.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        btn = QPushButton("Kiểm tra cập nhật tự động")
        btn.setObjectName("secondary")
        btn.clicked.connect(self.check_update_now)
        row.addWidget(btn)
        lay.addLayout(row)
        return panel

    def _build_support(self):
        panel = self._panel(
            "Hỗ trợ kỹ thuật",
            "Liên hệ hỗ trợ AN TU POS hoặc sử dụng công cụ chẩn đoán khi phần mềm gặp lỗi.",
        )
        lay = panel.layout()

        contact_box = QFrame()
        contact_box.setStyleSheet(
            "background:#F0FDF4;border:1px solid #BBF7D0;border-radius:12px;"
        )
        contact_lay = QVBoxLayout(contact_box)
        contact_lay.setContentsMargins(18, 16, 18, 16)
        contact_lay.setSpacing(9)

        contact_title = QLabel("Liên hệ hỗ trợ qua Facebook")
        contact_title.setStyleSheet(
            "color:#166534;font-size:14px;font-weight:900;border:none;"
        )
        contact_url = QLabel(SUPPORT_FACEBOOK_URL)
        contact_url.setTextInteractionFlags(Qt.TextSelectableByMouse)
        contact_url.setWordWrap(True)
        contact_url.setStyleSheet(
            "color:#15803D;font-size:12px;font-weight:700;border:none;"
        )
        contact_btn = QPushButton("Mở Facebook hỗ trợ")
        contact_btn.setObjectName("success")
        contact_btn.setMinimumWidth(210)
        contact_btn.setMinimumHeight(42)
        contact_btn.setCursor(Qt.PointingHandCursor)
        contact_btn.setStyleSheet("""
            QPushButton {
                background:#16A34A;
                color:#FFFFFF;
                border:1px solid #15803D;
                border-radius:10px;
                padding:10px 18px;
                font-size:13px;
                font-weight:900;
            }
            QPushButton:hover {
                background:#15803D;
                color:#FFFFFF;
                border-color:#166534;
            }
            QPushButton:pressed {
                background:#166534;
                color:#FFFFFF;
            }
            QPushButton:disabled {
                background:#DCFCE7;
                color:#166534;
                border-color:#86EFAC;
            }
        """)
        contact_btn.clicked.connect(self.open_support_facebook)

        contact_lay.addWidget(contact_title)
        contact_lay.addWidget(contact_url)
        contact_lay.addWidget(contact_btn, alignment=Qt.AlignLeft)
        lay.addWidget(contact_box)

        hint = QLabel(
            "Dữ liệu và log được lưu trong AppData của Windows, tách khỏi thư mục cài đặt để cập nhật an toàn."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        row=QHBoxLayout()
        log_btn=QPushButton("Mở thư mục log / dữ liệu"); log_btn.setObjectName("secondary"); log_btn.clicked.connect(self.open_log_folder)
        diag_btn=QPushButton("Kiểm tra hệ thống"); diag_btn.setObjectName("secondary"); diag_btn.clicked.connect(self.run_diagnostics)
        export_diag_btn=QPushButton("Xuất báo cáo kỹ thuật"); export_diag_btn.setObjectName("primary"); export_diag_btn.clicked.connect(self.export_diagnostics)
        backup_folder_btn=QPushButton("Mở thư mục backup"); backup_folder_btn.setObjectName("secondary"); backup_folder_btn.clicked.connect(self.open_backup_folder)
        row.addWidget(log_btn); row.addWidget(backup_folder_btn); row.addWidget(diag_btn); row.addWidget(export_diag_btn); row.addStretch()
        lay.addLayout(row)
        lay.addStretch()
        danger=QFrame()
        danger.setObjectName("factoryResetCard")
        danger.setStyleSheet("""
            QFrame#factoryResetCard {
                background:#FFF7F7;
                border:1px solid #FCA5A5;
                border-radius:14px;
            }
            QLabel#factoryResetTitle {
                color:#7F1D1D;
                font-size:14px;
                font-weight:900;
                border:none;
                background:transparent;
            }
            QLabel#factoryResetHint {
                color:#991B1B;
                font-size:13px;
                font-weight:700;
                border:none;
                background:transparent;
            }
            QPushButton#factoryResetButton {
                background:#B91C1C;
                color:#FFFFFF;
                border:1px solid #991B1B;
                border-radius:10px;
                padding:10px 18px;
                min-width:190px;
                min-height:42px;
                font-size:13px;
                font-weight:900;
            }
            QPushButton#factoryResetButton:hover {
                background:#991B1B;
                color:#FFFFFF;
                border-color:#7F1D1D;
            }
            QPushButton#factoryResetButton:pressed {
                background:#7F1D1D;
                color:#FFFFFF;
            }
            QPushButton#factoryResetButton:disabled {
                background:#FECACA;
                color:#7F1D1D;
                border-color:#FCA5A5;
            }
        """)
        dl=QHBoxLayout(danger)
        dl.setContentsMargins(18,16,18,16)
        dl.setSpacing(18)

        warning_box=QVBoxLayout()
        warning_box.setContentsMargins(0,0,0,0)
        warning_box.setSpacing(4)
        warning_title=QLabel("Khu vực nguy hiểm")
        warning_title.setObjectName("factoryResetTitle")
        warning=QLabel("Khôi phục cài đặt gốc sẽ xóa dữ liệu nghiệp vụ sau khi phần mềm tự tạo bản sao lưu an toàn.")
        warning.setObjectName("factoryResetHint")
        warning.setWordWrap(True)
        warning_box.addWidget(warning_title)
        warning_box.addWidget(warning)

        reset=QPushButton("Khôi phục cài đặt gốc")
        reset.setObjectName("factoryResetButton")
        reset.setCursor(Qt.PointingHandCursor)
        reset.setToolTip("Tạo backup rồi xóa dữ liệu nghiệp vụ để đưa phần mềm về trạng thái ban đầu")
        reset.clicked.connect(self.reset_factory)

        dl.addLayout(warning_box,1)
        dl.addWidget(reset,0,Qt.AlignVCenter)
        lay.addWidget(danger)
        return panel


    def _build_diagnostics_center(self):
        panel = self._panel(
            "Trung tâm chẩn đoán",
            "Kiểm tra nhanh database, backup, bản quyền, cập nhật, máy in và quyền ghi dữ liệu.",
        )
        lay = panel.layout()

        top = QHBoxLayout()
        self.diag_overall = QLabel("Chưa kiểm tra")
        self.diag_overall.setStyleSheet("font-size:15px;font-weight:900;color:#475569;")
        run_btn = QPushButton("Kiểm tra ngay")
        run_btn.setObjectName("primary")
        run_btn.clicked.connect(self.refresh_diagnostics_center)
        top.addWidget(self.diag_overall)
        top.addStretch()
        top.addWidget(run_btn)
        lay.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self.diag_grid = QGridLayout(body)
        self.diag_grid.setContentsMargins(0, 4, 0, 4)
        self.diag_grid.setHorizontalSpacing(12)
        self.diag_grid.setVerticalSpacing(12)
        scroll.setWidget(body)
        lay.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        export_btn = QPushButton("Xuất báo cáo kỹ thuật")
        export_btn.setObjectName("secondary")
        export_btn.clicked.connect(self.export_diagnostics)
        bottom.addWidget(export_btn)
        bottom.addStretch()
        lay.addLayout(bottom)
        return panel

    def _clear_diagnostic_cards(self):
        while self.diag_grid.count():
            item = self.diag_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def refresh_diagnostics_center(self):
        try:
            report = run_self_diagnostics()
            self._clear_diagnostic_cards()
            palette = {
                "ok": ("#ECFDF5", "#A7F3D0", "#047857", "TỐT"),
                "info": ("#EFF6FF", "#BFDBFE", "#1D4ED8", "THÔNG TIN"),
                "warning": ("#FFFBEB", "#FDE68A", "#B45309", "CẢNH BÁO"),
                "error": ("#FEF2F2", "#FECACA", "#B91C1C", "LỖI"),
            }
            overall = report.get("overall", "error")
            overall_text = {"ok":"Hệ thống đang hoạt động tốt", "warning":"Có mục cần chú ý", "error":"Phát hiện lỗi cần xử lý"}.get(overall, "Không xác định")
            self.diag_overall.setText(overall_text)
            self.diag_overall.setStyleSheet(f"font-size:15px;font-weight:900;color:{palette.get(overall, palette['error'])[2]};")

            for index, entry in enumerate(report.get("items", [])):
                status = entry.get("status", "error")
                bg, border, color, badge = palette.get(status, palette["error"])
                card = QFrame()
                card.setStyleSheet(f"QFrame{{background:{bg};border:1px solid {border};border-radius:12px;}} QLabel{{border:none;background:transparent;}}")
                card_lay = QVBoxLayout(card)
                card_lay.setContentsMargins(16, 14, 16, 14)
                card_lay.setSpacing(6)
                head = QHBoxLayout()
                title = QLabel(str(entry.get("title", "Kiểm tra")))
                title.setStyleSheet("color:#0F172A;font-size:14px;font-weight:900;")
                state = QLabel(badge)
                state.setStyleSheet(f"color:{color};font-size:11px;font-weight:900;")
                head.addWidget(title); head.addStretch(); head.addWidget(state)
                summary = QLabel(str(entry.get("summary", "")))
                summary.setWordWrap(True)
                summary.setStyleSheet("color:#334155;font-weight:800;")
                detail = QLabel(str(entry.get("detail", "")))
                detail.setWordWrap(True)
                detail.setStyleSheet("color:#64748B;font-size:12px;")
                card_lay.addLayout(head); card_lay.addWidget(summary)
                if entry.get("detail"):
                    card_lay.addWidget(detail)
                action = entry.get("fix_action")
                if action:
                    fix = QPushButton("Sửa tự động")
                    fix.setObjectName("secondary")
                    fix.clicked.connect(lambda checked=False, a=action: self.run_diagnostic_fix(a))
                    card_lay.addWidget(fix, alignment=Qt.AlignRight)
                self.diag_grid.addWidget(card, index // 2, index % 2)
        except Exception as exc:
            QMessageBox.critical(self, "Chẩn đoán hệ thống", str(exc))

    def run_diagnostic_fix(self, action):
        try:
            message = apply_safe_fix(action)
            QMessageBox.information(self, "Đã sửa", message)
            self.refresh_diagnostics_center()
            self.render_backups()
        except Exception as exc:
            QMessageBox.warning(self, "Không thể sửa tự động", str(exc))

    def _settings_nav_style(self, active=False):
        if active:
            return """
                QPushButton {
                    background:#2563EB;
                    color:#FFFFFF;
                    border:1px solid #2563EB;
                    border-radius:10px;
                    text-align:left;
                    padding-left:14px;
                    padding-right:14px;
                    font-weight:900;
                    min-height:46px;
                    max-height:46px;
                }
                QPushButton:hover { background:#1D4ED8; border-color:#1D4ED8; }
                QPushButton:pressed { background:#1E40AF; border-color:#1E40AF; }
            """
        return """
            QPushButton {
                background:#FFFFFF;
                color:#334155;
                border:1px solid #E2E8F0;
                border-radius:10px;
                text-align:left;
                padding-left:14px;
                padding-right:14px;
                font-weight:800;
                min-height:46px;
                max-height:46px;
            }
            QPushButton:hover {
                background:#F8FAFC;
                color:#1D4ED8;
                border-color:#BFDBFE;
            }
            QPushButton:pressed {
                background:#EFF6FF;
                color:#1D4ED8;
                border-color:#93C5FD;
            }
        """

    def open_section(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            active = i == index
            btn.setProperty("active", active)
            btn.setStyleSheet(self._settings_nav_style(active))

    def load_data(self):
        s = load_settings()
        self.store_name.setText(s.get("store_name", ""))
        self.address.setText(s.get("address", "") or "")
        self.phone.setText(s.get("phone", "") or "")
        self.footer.setText(s.get("receipt_footer", "") or "")
        self.paper_size.setCurrentText(s.get("receipt_paper_size", "80mm") or "80mm")
        self.printer_name.setCurrentText(s.get("receipt_printer_name", "") or "")
        self.logo_path.setText(s.get("receipt_logo_path", "") or "")
        self.qr_data.setText(s.get("receipt_qr_data", "") or "")
        self.qr_caption.setText(s.get("receipt_qr_caption", "Quét mã để chuyển khoản") or "")
        self.password.setText(s.get("app_password", "") or "")
        self.auto_backup.setChecked(str(s.get("auto_backup", "True")) == "True")
        idx = self.backup_time.findText(s.get("backup_time", "10m") or "10m")
        if idx >= 0:
            self.backup_time.setCurrentIndex(idx)
        self.render_backups()

    def save(self, checked=False, show_message=True):
        update_settings({
            "store_name": self.store_name.text().strip(),
            "address": self.address.text().strip(),
            "phone": self.phone.text().strip(),
            "receipt_footer": self.footer.text().strip(),
            "receipt_paper_size": self.paper_size.currentText(),
            "receipt_printer_name": self.printer_name.currentText().strip(),
            "receipt_logo_path": self.logo_path.text().strip(),
            "receipt_qr_data": self.qr_data.text().strip(),
            "receipt_qr_caption": self.qr_caption.text().strip(),
            "app_password": self.password.text(),
            "auto_backup": "True" if self.auto_backup.isChecked() else "False",
            "backup_time": self.backup_time.currentText(),
        })
        if show_message:
            QMessageBox.information(self, "Thành công", "Đã lưu cài đặt.")


    def open_update_download_page(self):
        if not QDesktopServices.openUrl(QUrl(UPDATE_DOWNLOAD_URL)):
            QMessageBox.warning(
                self,
                "Không mở được liên kết",
                "Không thể mở trang tải bản cập nhật. Hãy sao chép liên kết hiển thị trong phần Cập nhật.",
            )

    def open_support_facebook(self):
        if not QDesktopServices.openUrl(QUrl(SUPPORT_FACEBOOK_URL)):
            QMessageBox.warning(
                self,
                "Không mở được liên kết",
                "Không thể mở Facebook hỗ trợ. Hãy sao chép liên kết hiển thị trong phần Hỗ trợ kỹ thuật.",
            )

    def check_update_now(self):
        try:
            cfg = get_update_config()
            if not cfg.get("enabled"):
                QMessageBox.information(
                    self,
                    "Cập nhật",
                    "Tự động cập nhật đang tắt. Hãy cấu hình enabled=true và manifest_url trong update_config.json khi bạn có link cập nhật."
                )
                return
            info = check_for_update()
            self.update_status.setText(info.get("message", "Đã kiểm tra cập nhật."))
            if info.get("available"):
                dialog = UpdateDialog(info, self)
                dialog.exec()
            else:
                QMessageBox.information(self, "Cập nhật", info.get("message", "Không có bản cập nhật mới."))
        except Exception as e:
            QMessageBox.warning(self, "Cập nhật", str(e))

    def open_log_folder(self):
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", str(APP_DATA_DIR)])
            else:
                QMessageBox.information(self, "Thư mục dữ liệu", str(APP_DATA_DIR))
        except Exception as e:
            QMessageBox.warning(self, "Lỗi", str(e))

    def open_backup_folder(self):
        try:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", str(BACKUP_DIR)])
            else:
                QMessageBox.information(self, "Thư mục backup", str(BACKUP_DIR))
        except Exception as e:
            QMessageBox.warning(self, "Lỗi", str(e))

    def run_diagnostics(self):
        try:
            health = startup_health_summary()
            report = build_diagnostic_report()
            db = report.get("database", {})
            backup = report.get("backup", {})
            update = report.get("update", {})
            last_update = update.get("last_result") or {}

            lines = [
                f"Database: {'Tốt' if db.get('valid') else db.get('message', 'Chưa xác định')}",
                f"Dung lượng database: {int(db.get('size', 0) or 0) / 1024 / 1024:.2f} MB",
                f"Số backup: {backup.get('count', 0)} (hợp lệ: {backup.get('valid_count', 0)})",
                f"Update gần nhất: {'Thành công' if last_update.get('ok') is True else 'Thất bại' if last_update.get('ok') is False else 'Chưa có'}",
                f"Ổ đĩa còn trống: {int(report.get('storage', {}).get('free', 0) or 0) / 1024 / 1024 / 1024:.2f} GB",
            ]

            if health.get("ok"):
                QMessageBox.information(
                    self,
                    "Kiểm tra hệ thống",
                    "PASS - Các kiểm tra chính đang ổn.\n\n" + "\n".join(lines),
                )
            else:
                QMessageBox.warning(
                    self,
                    "Kiểm tra hệ thống",
                    "Phát hiện vấn đề:\n- "
                    + "\n- ".join(health.get("issues", []))
                    + "\n\n"
                    + "\n".join(lines),
                )
        except Exception as e:
            QMessageBox.critical(self, "Kiểm tra hệ thống", str(e))

    def export_diagnostics(self):
        default = str(Path.home() / "antu_pos_diagnostic_report.json")
        target, _ = QFileDialog.getSaveFileName(
            self,
            "Lưu báo cáo kỹ thuật",
            default,
            "JSON (*.json)",
        )
        if not target:
            return
        try:
            path = export_diagnostic_report(target)
            QMessageBox.information(
                self,
                "Đã xuất báo cáo",
                f"Đã tạo báo cáo kỹ thuật:\n{path}\n\n"
                "Báo cáo không chứa mật khẩu người dùng.",
            )
        except Exception as e:
            QMessageBox.critical(self, "Lỗi xuất báo cáo", str(e))

    def create_backup_now(self):
        try:
            path = create_backup()
            self.render_backups()
            QMessageBox.information(self, "Thành công", f"Đã tạo backup và kiểm tra hợp lệ:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def export_backup_to_file(self):
        target, _ = QFileDialog.getSaveFileName(self, "Chọn nơi lưu backup", str(Path.home() / "antu_pos_backup.db"), "Database (*.db)")
        if not target:
            return
        try:
            path = create_backup(target)
            QMessageBox.information(self, "Thành công", f"Đã xuất backup hợp lệ ra:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def restore_from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file backup", str(Path.home()), "Database (*.db)")
        if not path:
            return
        ok, msg = validate_backup_file(path)
        if not ok:
            QMessageBox.critical(self, "Backup không hợp lệ", msg)
            return
        if QMessageBox.question(self, "Xác nhận", "Khôi phục backup sẽ ghi đè dữ liệu hiện tại. Phần mềm sẽ tự tạo backup an toàn trước khi khôi phục. Tiếp tục?") != QMessageBox.Yes:
            return
        try:
            restore_backup(path)
            QMessageBox.information(self, "Thành công", "Đã khôi phục dữ liệu. Dữ liệu hiện tại đã được backup trước khi ghi đè. Nên khởi động lại phần mềm.")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def reset_factory(self):
        if QMessageBox.warning(
            self,
            "Cảnh báo",
            "Thao tác này sẽ xóa sản phẩm, hóa đơn, nhập hàng, khách hàng và nhà cung cấp. Phần mềm sẽ tự tạo backup trước. Tiếp tục?",
            QMessageBox.Yes | QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            create_backup()
            factory_reset(include_settings=False)
            QMessageBox.information(self, "Hoàn thành", "Đã khôi phục cài đặt gốc. Dữ liệu cũ đã được backup tự động.")
            self.render_backups()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def render_backups(self):
        rows = list_backups()
        self.backup_table.setRowCount(0)
        for item in rows:
            row = self.backup_table.rowCount()
            self.backup_table.insertRow(row)
            size_mb = item["size"] / 1024 / 1024
            values = [item["name"], item["modified"], f"{size_mb:.2f} MB", item.get("status", ""), item.get("reason", ""), item["path"]]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col in (2, 3):
                    cell.setTextAlignment(Qt.AlignCenter)
                self.backup_table.setItem(row, col, cell)
