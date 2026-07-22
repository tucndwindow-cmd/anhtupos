from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QDateEdit, QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QMessageBox, QFileDialog, QDialog, QFormLayout, QLineEdit,
    QDoubleSpinBox, QDialogButtonBox, QTabWidget, QAbstractItemView,
)

from services.auth_service import current_user
from services.hkd_accounting_service import (
    BOOK_S1A, BOOK_S2A, add_adjustment, book_summary,
    delete_adjustment, export_book_excel, export_book_pdf,
    get_profile, is_period_locked, list_book_entries, lock_period,
    save_profile, unlock_period,
)


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


class ProfileDialog(QDialog):
    def __init__(self, profile: dict, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.setWindowTitle("Cấu hình sổ kế toán hộ kinh doanh")
        self.resize(620, 500)
        self.setMinimumSize(580, 470)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QLabel { color:#334155; font-weight:700; }
            QLineEdit, QComboBox, QDoubleSpinBox {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:8px 10px; min-height:34px;
            }
            QPushButton { min-height:38px; border-radius:9px; padding:8px 16px; font-weight:900; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        title = QLabel("Thông tin hộ/cá nhân kinh doanh")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        hint = QLabel(
            "Chọn đúng mẫu sổ đang áp dụng theo phương pháp thuế của hộ kinh doanh. "
            "Các tỷ lệ thuế chỉ dùng để theo dõi dự kiến trong phần mềm."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748B;font-weight:500;")
        layout.addWidget(title)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(18)
        self.business_name = QLineEdit(profile.get("business_name", ""))
        self.tax_code = QLineEdit(profile.get("tax_code", ""))
        self.address = QLineEdit(profile.get("address", ""))
        self.representative = QLineEdit(profile.get("representative", ""))
        self.book_type = QComboBox()
        self.book_type.addItems([BOOK_S1A, BOOK_S2A])
        self.book_type.setCurrentText(profile.get("book_type", BOOK_S2A))
        self.industry = QLineEdit(
            profile.get("industry_group", "Phân phối, cung cấp hàng hóa")
        )
        self.vat_rate = QDoubleSpinBox()
        self.vat_rate.setRange(0, 100)
        self.vat_rate.setDecimals(2)
        self.vat_rate.setSuffix(" %")
        self.vat_rate.setValue(float(profile.get("vat_rate", 1) or 0))
        self.pit_rate = QDoubleSpinBox()
        self.pit_rate.setRange(0, 100)
        self.pit_rate.setDecimals(2)
        self.pit_rate.setSuffix(" %")
        self.pit_rate.setValue(float(profile.get("pit_rate", 0.5) or 0))
        self.preparer_name = QLineEdit(profile.get("preparer_name", ""))
        self.owner_name = QLineEdit(
            profile.get("owner_name", "") or profile.get("representative", "")
        )
        self.signing_place = QLineEdit(profile.get("signing_place", ""))
        self.signing_place.setPlaceholderText("Ví dụ: TP. Hồ Chí Minh")

        form.addRow("Tên hộ kinh doanh", self.business_name)
        form.addRow("Mã số thuế", self.tax_code)
        form.addRow("Địa chỉ", self.address)
        form.addRow("Người đại diện", self.representative)
        form.addRow("Mẫu sổ áp dụng", self.book_type)
        form.addRow("Nhóm ngành nghề", self.industry)
        form.addRow("Tỷ lệ GTGT dự kiến", self.vat_rate)
        form.addRow("Tỷ lệ TNCN dự kiến", self.pit_rate)
        form.addRow("Người lập biểu", self.preparer_name)
        form.addRow("Chủ hộ ký sổ", self.owner_name)
        form.addRow("Địa danh ký sổ", self.signing_place)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.button(QDialogButtonBox.Save).setText("Lưu cấu hình")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def data(self):
        return {
            "business_name": self.business_name.text().strip(),
            "tax_code": self.tax_code.text().strip(),
            "address": self.address.text().strip(),
            "representative": self.representative.text().strip(),
            "currency": "VND",
            "book_type": self.book_type.currentText(),
            "industry_group": self.industry.text().strip(),
            "vat_rate": self.vat_rate.value(),
            "pit_rate": self.pit_rate.value(),
            "preparer_name": self.preparer_name.text().strip(),
            "owner_name": self.owner_name.text().strip(),
            "signing_place": self.signing_place.text().strip(),
        }


class AdjustmentDialog(QDialog):
    def __init__(self, industry_group="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Thêm dòng điều chỉnh doanh thu")
        self.resize(520, 390)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QLineEdit, QDateEdit, QDoubleSpinBox {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:8px 10px; min-height:34px;
            }
            QLabel { color:#334155; font-weight:700; }
            QPushButton { min-height:38px; border-radius:9px; padding:8px 16px; font-weight:900; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        hint = QLabel(
            "Dòng điều chỉnh dùng để bổ sung hoặc giảm doanh thu mà không xóa dữ liệu hóa đơn gốc. "
            "Nhập số âm để giảm doanh thu."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748B;font-weight:500;")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.book_date = QDateEdit(QDate.currentDate())
        self.book_date.setCalendarPopup(True)
        self.book_date.setDisplayFormat("dd/MM/yyyy")
        self.document_no = QLineEdit()
        self.description = QLineEdit()
        self.description.setPlaceholderText("Ví dụ: Điều chỉnh giảm doanh thu hóa đơn...")
        self.amount = QDoubleSpinBox()
        self.amount.setRange(-999999999999, 999999999999)
        self.amount.setDecimals(0)
        self.amount.setSingleStep(10000)
        self.amount.setSuffix(" đ")
        self.industry = QLineEdit(industry_group)
        self.note = QLineEdit()

        form.addRow("Ngày ghi sổ", self.book_date)
        form.addRow("Số chứng từ", self.document_no)
        form.addRow("Diễn giải *", self.description)
        form.addRow("Số tiền điều chỉnh *", self.amount)
        form.addRow("Nhóm ngành nghề", self.industry)
        form.addRow("Ghi chú", self.note)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.button(QDialogButtonBox.Save).setText("Lưu điều chỉnh")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate(self):
        if not self.description.text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập diễn giải.")
            return
        if self.amount.value() == 0:
            QMessageBox.warning(
                self, "Thiếu dữ liệu", "Số tiền điều chỉnh phải khác 0."
            )
            return
        self.accept()

    def data(self):
        return {
            "book_date": self.book_date.date().toString("yyyy-MM-dd"),
            "document_no": self.document_no.text().strip(),
            "description": self.description.text().strip(),
            "amount": self.amount.value(),
            "industry_group": self.industry.text().strip(),
            "note": self.note.text().strip(),
        }


class StatCard(QFrame):
    def __init__(self, title, value, color):
        super().__init__()
        self.setMinimumHeight(92)
        self.setStyleSheet(f"""
            QFrame {{
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:13px;
                border-left:5px solid {color};
            }}
            QLabel#statTitle {{
                color:#64748B; font-size:12px; font-weight:800; border:none;
            }}
            QLabel#statValue {{
                color:#0F172A; font-size:20px; font-weight:900; border:none;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        title_label = QLabel(title)
        title_label.setObjectName("statTitle")
        value_label = QLabel(value)
        value_label.setObjectName("statValue")
        layout.addWidget(title_label)
        layout.addWidget(value_label)


class HKDAccountingPage(QWidget):
    title = "Sổ kế toán HKD"

    def __init__(self):
        super().__init__()
        self.profile = get_profile()
        self.entries = []
        self.setObjectName("hkdAccountingPage")
        self.setStyleSheet("""
            QWidget#hkdAccountingPage { background:#F5F7FB; color:#0F172A; }
            QFrame#toolbar, QFrame#tableCard, QFrame#notice {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLabel#noticeTitle { color:#1E3A8A; font-size:13px; font-weight:900; }
            QLabel#noticeText { color:#526176; font-size:12px; font-weight:600; }
            QComboBox, QDateEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:7px 10px; min-height:34px;
            }
            QPushButton {
                min-height:38px; border-radius:9px; padding:8px 13px;
                font-size:12px; font-weight:900;
            }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8; }
            QPushButton#success { background:#059669; color:#FFFFFF; border:1px solid #047857; }
            QPushButton#secondary { background:#FFFFFF; color:#334155; border:1px solid #CBD5E1; }
            QPushButton#warning { background:#FEF3C7; color:#92400E; border:1px solid #F59E0B; }
            QPushButton#danger { background:#FFF1F2; color:#BE123C; border:1px solid #FECDD3; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A; border:none;
                alternate-background-color:#F8FAFC; gridline-color:#E2E8F0;
                selection-background-color:#DBEAFE; selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#EFF6FF; color:#334155; padding:10px 7px;
                border:none; border-bottom:1px solid #CBD5E1; font-weight:900;
            }
            QTableWidget::item { padding:6px; }
        """)
        self._build()
        self.refresh_data()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        notice = QFrame()
        notice.setObjectName("notice")
        notice_layout = QVBoxLayout(notice)
        notice_layout.setContentsMargins(15, 12, 15, 12)
        notice_title = QLabel("Sổ doanh thu dành cho hộ/cá nhân kinh doanh")
        notice_title.setObjectName("noticeTitle")
        notice_text = QLabel(
            "Dữ liệu được lấy từ hóa đơn hoàn tất, tự trừ giá trị trả hàng và cho phép thêm dòng điều chỉnh. "
            "Khi khóa kỳ, phần mềm sẽ chặn xóa hóa đơn, trả hàng và xóa phiếu nhập thuộc kỳ đó. "
            "Hãy xác nhận mẫu sổ và phương pháp thuế với cơ quan thuế quản lý trước khi dùng chính thức."
        )
        notice_text.setObjectName("noticeText")
        notice_text.setWordWrap(True)
        notice_layout.addWidget(notice_title)
        notice_layout.addWidget(notice_text)
        root.addWidget(notice)

        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(14, 12, 14, 12)
        toolbar_layout.setSpacing(9)

        self.book_type = QComboBox()
        self.book_type.addItems([BOOK_S1A, BOOK_S2A])
        self.book_type.setCurrentText(
            self.profile.get("book_type", BOOK_S2A)
        )
        self.book_type.currentTextChanged.connect(self.refresh_data)

        today = QDate.currentDate()
        self.start_date = QDateEdit(QDate(today.year(), today.month(), 1))
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd/MM/yyyy")
        self.end_date = QDateEdit(today)
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("dd/MM/yyyy")

        toolbar_layout.addWidget(QLabel("Mẫu sổ"))
        toolbar_layout.addWidget(self.book_type)
        toolbar_layout.addWidget(QLabel("Từ ngày"))
        toolbar_layout.addWidget(self.start_date)
        toolbar_layout.addWidget(QLabel("Đến ngày"))
        toolbar_layout.addWidget(self.end_date)

        refresh_btn = QPushButton("Lọc dữ liệu")
        refresh_btn.setObjectName("primary")
        refresh_btn.clicked.connect(self.refresh_data)
        toolbar_layout.addWidget(refresh_btn)
        toolbar_layout.addStretch()

        config_btn = QPushButton("Cấu hình hộ KD")
        config_btn.setObjectName("secondary")
        config_btn.clicked.connect(self.configure_profile)
        toolbar_layout.addWidget(config_btn)

        adjustment_btn = QPushButton("Thêm điều chỉnh")
        adjustment_btn.setObjectName("secondary")
        adjustment_btn.clicked.connect(self.add_adjustment_row)
        toolbar_layout.addWidget(adjustment_btn)

        self.lock_btn = QPushButton("Khóa kỳ")
        self.lock_btn.setObjectName("warning")
        self.lock_btn.clicked.connect(self.toggle_period_lock)
        toolbar_layout.addWidget(self.lock_btn)
        root.addWidget(toolbar)

        self.stats_layout = QHBoxLayout()
        self.stats_layout.setSpacing(10)
        root.addLayout(self.stats_layout)

        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)

        actions = QHBoxLayout()
        actions.setContentsMargins(14, 12, 14, 8)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "color:#64748B;font-size:12px;font-weight:700;"
        )
        actions.addWidget(self.status_label)
        actions.addStretch()

        delete_btn = QPushButton("Xóa dòng điều chỉnh")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self.delete_selected_adjustment)
        actions.addWidget(delete_btn)

        excel_btn = QPushButton("Xuất Excel")
        excel_btn.setObjectName("success")
        excel_btn.clicked.connect(self.export_excel)
        actions.addWidget(excel_btn)

        pdf_btn = QPushButton("Xuất PDF")
        pdf_btn.setObjectName("primary")
        pdf_btn.clicked.connect(self.export_pdf)
        actions.addWidget(pdf_btn)
        table_layout.addLayout(actions)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

    def period(self):
        start = self.start_date.date().toString("yyyy-MM-dd")
        end = self.end_date.date().toString("yyyy-MM-dd")
        if start > end:
            raise ValueError("Ngày bắt đầu không được lớn hơn ngày kết thúc.")
        return start, end

    def refresh_stats(self, summary):
        while self.stats_layout.count():
            item = self.stats_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.stats_layout.addWidget(
            StatCard("Số dòng ghi sổ", f'{summary["rows"]:,}', "#2563EB")
        )
        self.stats_layout.addWidget(
            StatCard("Tổng doanh thu", money(summary["revenue"]), "#059669")
        )
        self.stats_layout.addWidget(
            StatCard("Thuế GTGT dự kiến", money(summary["vat_estimate"]), "#7C3AED")
        )
        self.stats_layout.addWidget(
            StatCard("Thuế TNCN dự kiến", money(summary["pit_estimate"]), "#F59E0B")
        )

    def refresh_data(self):
        try:
            start, end = self.period()
            book_type = self.book_type.currentText()
            self.profile = get_profile()
            self.entries = list_book_entries(start, end, book_type)
            summary = book_summary(self.entries)
            self.refresh_stats(summary)
            self.render_table(book_type)

            locked = is_period_locked(book_type, start, end)
            self.lock_btn.setText("Mở khóa kỳ" if locked else "Khóa kỳ")
            self.lock_btn.setObjectName("danger" if locked else "warning")
            self.lock_btn.style().unpolish(self.lock_btn)
            self.lock_btn.style().polish(self.lock_btn)
            self.status_label.setText(
                f"{book_type} • {start} → {end} • "
                + ("ĐÃ KHÓA KỲ" if locked else "Đang mở")
            )
        except Exception as exc:
            QMessageBox.critical(self, "Không tải được sổ", str(exc))

    def render_table(self, book_type):
        if book_type == BOOK_S1A:
            headers = ["STT", "Ngày ghi sổ", "Diễn giải doanh thu", "Số tiền"]
        else:
            headers = [
                "STT", "Số hóa đơn/chứng từ", "Ngày chứng từ",
                "Mã SP", "Diễn giải sản phẩm", "Nhóm ngành nghề", "Doanh thu",
                "GTGT dự kiến", "TNCN dự kiến",
            ]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self.entries))

        for row_index, entry in enumerate(self.entries):
            if book_type == BOOK_S1A:
                values = [
                    row_index + 1,
                    entry.get("book_date", ""),
                    entry.get("description", ""),
                    money(entry.get("amount", 0)),
                ]
            else:
                values = [
                    row_index + 1,
                    entry.get("document_no", ""),
                    entry.get("book_date", ""),
                    entry.get("sku", ""),
                    entry.get("description", ""),
                    entry.get("industry_group", ""),
                    money(entry.get("amount", 0)),
                    money(entry.get("vat_estimate", 0)),
                    money(entry.get("pit_estimate", 0)),
                ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col == 0:
                    item.setData(Qt.UserRole, entry)
                if col == len(values) - 1 or (
                    book_type == BOOK_S2A and col in (6, 7, 8)
                ):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row_index, col, item)

        header = self.table.horizontalHeader()
        if book_type == BOOK_S1A:
            header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(2, QHeaderView.Stretch)
            header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        else:
            for col in (0, 1, 2, 3, 6, 7, 8):
                header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(4, QHeaderView.Stretch)
            header.setSectionResizeMode(5, QHeaderView.Stretch)

    def configure_profile(self):
        dialog = ProfileDialog(get_profile(), self)
        if dialog.exec() == QDialog.Accepted:
            try:
                save_profile(dialog.data())
                self.profile = get_profile()
                self.book_type.setCurrentText(
                    self.profile.get("book_type", BOOK_S2A)
                )
                self.refresh_data()
                QMessageBox.information(
                    self, "Đã lưu", "Đã cập nhật cấu hình sổ kế toán HKD."
                )
            except Exception as exc:
                QMessageBox.critical(self, "Không lưu được", str(exc))

    def add_adjustment_row(self):
        try:
            start, end = self.period()
            if is_period_locked(self.book_type.currentText(), start, end):
                QMessageBox.warning(
                    self, "Kỳ đã khóa", "Hãy mở khóa kỳ trước khi thêm điều chỉnh."
                )
                return
            dialog = AdjustmentDialog(
                get_profile().get("industry_group", ""), self
            )
            if dialog.exec() == QDialog.Accepted:
                data = dialog.data()
                add_adjustment(
                    **data,
                    created_by=current_user().username,
                )
                self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Không thêm được", str(exc))

    def delete_selected_adjustment(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.information(
                self, "Chưa chọn", "Hãy chọn một dòng điều chỉnh."
            )
            return
        item = self.table.item(selected, 0)
        entry = item.data(Qt.UserRole) if item else None
        if not entry or entry.get("source") != "adjustment":
            QMessageBox.information(
                self,
                "Không thể xóa",
                "Chỉ có thể xóa dòng điều chỉnh thủ công; dữ liệu hóa đơn phải sửa tại trang Hóa đơn.",
            )
            return
        start, end = self.period()
        if is_period_locked(self.book_type.currentText(), start, end):
            QMessageBox.warning(
                self, "Kỳ đã khóa", "Hãy mở khóa kỳ trước khi xóa điều chỉnh."
            )
            return
        if QMessageBox.question(
            self, "Xác nhận", "Xóa dòng điều chỉnh đang chọn?"
        ) == QMessageBox.Yes:
            delete_adjustment(entry["source_id"])
            self.refresh_data()

    def toggle_period_lock(self):
        try:
            start, end = self.period()
            book_type = self.book_type.currentText()
            if is_period_locked(book_type, start, end):
                if QMessageBox.question(
                    self,
                    "Mở khóa kỳ",
                    "Mở khóa kỳ này để cho phép thêm/xóa dòng điều chỉnh?",
                ) == QMessageBox.Yes:
                    unlock_period(book_type, start, end)
            else:
                if QMessageBox.question(
                    self,
                    "Khóa kỳ kế toán",
                    "Sau khi khóa, phần mềm sẽ chặn thêm/xóa điều chỉnh, xóa hóa đơn, "
                    "trả hàng và xóa phiếu nhập thuộc đúng kỳ này. Tiếp tục?",
                ) == QMessageBox.Yes:
                    lock_period(
                        book_type, start, end, current_user().username
                    )
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Không thay đổi được kỳ", str(exc))

    def export_excel(self):
        try:
            start, end = self.period()
            default_name = (
                f"{self.book_type.currentText().replace('-', '_')}_"
                f"{start}_{end}.xlsx"
            )
            path, _ = QFileDialog.getSaveFileName(
                self, "Xuất sổ Excel", default_name, "Excel (*.xlsx)"
            )
            if not path:
                return
            if not path.lower().endswith(".xlsx"):
                path += ".xlsx"
            export_book_excel(
                path, self.entries, get_profile(),
                self.book_type.currentText(), start, end
            )
            QMessageBox.information(
                self, "Xuất thành công", f"Đã tạo file:\n{path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được Excel", str(exc))

    def export_pdf(self):
        try:
            start, end = self.period()
            default_name = (
                f"{self.book_type.currentText().replace('-', '_')}_"
                f"{start}_{end}.pdf"
            )
            path, _ = QFileDialog.getSaveFileName(
                self, "Xuất sổ PDF", default_name, "PDF (*.pdf)"
            )
            if not path:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            export_book_pdf(
                path, self.entries, get_profile(),
                self.book_type.currentText(), start, end
            )
            QMessageBox.information(
                self, "Xuất thành công", f"Đã tạo file:\n{path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được PDF", str(exc))
