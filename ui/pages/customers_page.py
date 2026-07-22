from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox, QSpinBox, QDoubleSpinBox, QFrame,
    QComboBox, QDateEdit, QTextEdit, QTabWidget, QFileDialog,
    QAbstractItemView,
)

from services.customer_service import (
    DEFAULT_TIERS, list_customers, get_customer, create_customer,
    update_customer, delete_customer, customer_stats, reset_customer_points,
    customer_purchase_history, customer_point_history, customer_debt_amount,
    export_customers_excel,
)
from ui.ui_polish import apply_dialog_readability


def money(value):
    try:
        return f"{float(value or 0):,.0f} đ"
    except Exception:
        return "0 đ"


class CustomerDialog(QDialog):
    def __init__(self, parent=None, customer=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.customer = customer or {}
        self.setWindowTitle("Thông tin khách hàng")
        self.resize(620, 620)
        self.setMinimumSize(580, 560)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QLabel { color:#334155; font-weight:700; }
            QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QTextEdit {
                background:#FFFFFF; border:1px solid #CBD5E1; border-radius:9px;
                padding:8px 10px; min-height:34px;
            }
            QPushButton { min-height:38px; border-radius:9px; padding:8px 16px; font-weight:900; }
        """)
        self._build()
        self._load()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        title = QLabel("HỒ SƠ KHÁCH HÀNG")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setVerticalSpacing(11)
        self.name_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.email_input = QLineEdit()
        self.birthday_input = QDateEdit()
        self.birthday_input.setCalendarPopup(True)
        self.birthday_input.setDisplayFormat("dd/MM/yyyy")
        self.birthday_input.setSpecialValueText("Chưa nhập")
        self.birthday_input.setMinimumDate(QDate(1900, 1, 1))
        self.birthday_input.setDate(self.birthday_input.minimumDate())
        self.address_input = QLineEdit()
        self.points_input = QSpinBox()
        self.points_input.setMaximum(999999999)
        self.spent_input = QDoubleSpinBox()
        self.spent_input.setMaximum(999999999999)
        self.spent_input.setDecimals(0)
        self.note_input = QTextEdit()
        self.note_input.setMaximumHeight(90)

        form.addRow("Tên khách hàng *", self.name_input)
        form.addRow("Số điện thoại", self.phone_input)
        form.addRow("Email", self.email_input)
        form.addRow("Ngày sinh", self.birthday_input)
        form.addRow("Địa chỉ", self.address_input)
        form.addRow("Điểm tích lũy", self.points_input)
        form.addRow("Tổng đã mua", self.spent_input)
        form.addRow("Ghi chú", self.note_input)
        layout.addLayout(form)

        hint = QLabel(
            "Hạng thành viên được phần mềm tự tính lại dựa trên tổng doanh thu của khách."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748B;font-weight:600;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu khách hàng")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load(self):
        customer = self.customer
        self.name_input.setText(str(customer.get("name", "") or ""))
        self.phone_input.setText(str(customer.get("phone", "") or ""))
        self.email_input.setText(str(customer.get("email", "") or ""))
        birthday = str(customer.get("birthday", "") or "")[:10]
        if birthday:
            parsed = QDate.fromString(birthday, "yyyy-MM-dd")
            if parsed.isValid():
                self.birthday_input.setDate(parsed)
        self.address_input.setText(str(customer.get("address", "") or ""))
        self.points_input.setValue(int(float(customer.get("points", 0) or 0)))
        self.spent_input.setValue(float(customer.get("total_spent", 0) or 0))
        self.note_input.setPlainText(str(customer.get("note", "") or ""))

    def accept(self):
        if not self.name_input.text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập tên khách hàng.")
            return
        super().accept()

    def data(self):
        birthday = ""
        if self.birthday_input.date() != self.birthday_input.minimumDate():
            birthday = self.birthday_input.date().toString("yyyy-MM-dd")
        return {
            "name": self.name_input.text().strip(),
            "phone": self.phone_input.text().strip(),
            "email": self.email_input.text().strip(),
            "birthday": birthday,
            "address": self.address_input.text().strip(),
            "points": self.points_input.value(),
            "total_spent": self.spent_input.value(),
            "note": self.note_input.toPlainText().strip(),
        }


class CustomerDetailDialog(QDialog):
    def __init__(self, customer, parent=None):
        super().__init__(parent)
        self.customer = get_customer(customer["id"]) or customer
        self.setWindowTitle(f"Hồ sơ khách hàng - {self.customer.get('name','')}")
        self.resize(940, 680)
        self.setMinimumSize(820, 580)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QFrame#profileCard {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLabel#name { color:#0F172A; font-size:21px; font-weight:900; }
            QLabel#meta { color:#64748B; font-size:12px; font-weight:700; }
            QLabel#metric { color:#172033; font-size:16px; font-weight:900; }
            QTabWidget::pane { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px; }
            QTabBar::tab { padding:9px 16px; font-weight:800; }
            QTableWidget { border:none; gridline-color:#E2E8F0; alternate-background-color:#F8FAFC; }
            QHeaderView::section { background:#EFF6FF; padding:9px; font-weight:900; border:none; }
            QPushButton { min-height:38px; padding:8px 18px; font-weight:900; }
        """)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("profileCard")
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(18, 15, 18, 15)

        info = QVBoxLayout()
        name = QLabel(self.customer.get("name", ""))
        name.setObjectName("name")
        meta = QLabel(
            f"{self.customer.get('customer_code','')} • "
            f"{self.customer.get('phone','Không có SĐT')} • "
            f"Hạng {self.customer.get('member_tier','Đồng')}"
        )
        meta.setObjectName("meta")
        info.addWidget(name)
        info.addWidget(meta)
        card_layout.addLayout(info, 1)

        for title, value in [
            ("Tổng đã mua", money(self.customer.get("total_spent", 0))),
            ("Lợi nhuận", money(self.customer.get("total_profit", 0))),
            ("Điểm", f"{float(self.customer.get('points',0)):,.0f}"),
            ("Công nợ", money(customer_debt_amount(self.customer["id"]))),
        ]:
            box = QVBoxLayout()
            label = QLabel(title)
            label.setObjectName("meta")
            metric = QLabel(value)
            metric.setObjectName("metric")
            box.addWidget(label)
            box.addWidget(metric)
            card_layout.addLayout(box)
        root.addWidget(card)

        tabs = QTabWidget()
        self.purchase_table = QTableWidget()
        self.point_table = QTableWidget()
        self.profile_text = QTextEdit()
        self.profile_text.setReadOnly(True)
        tabs.addTab(self.purchase_table, "Lịch sử mua hàng")
        tabs.addTab(self.point_table, "Lịch sử điểm")
        tabs.addTab(self.profile_text, "Thông tin liên hệ")
        root.addWidget(tabs, 1)

        self._load_purchase_history()
        self._load_point_history()
        self._load_profile()

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Đóng")
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _load_purchase_history(self):
        rows = customer_purchase_history(self.customer["id"])
        headers = [
            "Mã hóa đơn", "Thời gian", "Tổng tiền", "Đã trả hàng",
            "Lợi nhuận", "Thanh toán", "Trạng thái",
        ]
        self.purchase_table.setColumnCount(len(headers))
        self.purchase_table.setHorizontalHeaderLabels(headers)
        self.purchase_table.setRowCount(len(rows))
        self.purchase_table.setAlternatingRowColors(True)
        self.purchase_table.verticalHeader().setVisible(False)
        for r, row in enumerate(rows):
            values = [
                row.get("invoice_number", ""),
                row.get("created_at", ""),
                money(row.get("total_amount", 0)),
                money(row.get("returned_amount", 0)),
                money(row.get("profit", 0)),
                row.get("payment_method", ""),
                row.get("status", ""),
            ]
            for c, value in enumerate(values):
                self.purchase_table.setItem(r, c, QTableWidgetItem(str(value)))
        header = self.purchase_table.horizontalHeader()
        for col in range(len(headers)):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)

    def _load_point_history(self):
        rows = customer_point_history(self.customer["id"])
        headers = ["Thời gian", "Loại", "Điểm", "Tham chiếu", "Ghi chú"]
        self.point_table.setColumnCount(len(headers))
        self.point_table.setHorizontalHeaderLabels(headers)
        self.point_table.setRowCount(len(rows))
        self.point_table.setAlternatingRowColors(True)
        self.point_table.verticalHeader().setVisible(False)
        for r, row in enumerate(rows):
            values = [
                row.get("created_at", ""),
                row.get("transaction_type", ""),
                f"{float(row.get('points',0)):g}",
                f"{row.get('reference_type','')} #{row.get('reference_id','')}".strip(),
                row.get("note", ""),
            ]
            for c, value in enumerate(values):
                self.point_table.setItem(r, c, QTableWidgetItem(str(value)))
        header = self.point_table.horizontalHeader()
        for col in range(len(headers)):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)

    def _load_profile(self):
        c = self.customer
        text = (
            f"Mã khách hàng: {c.get('customer_code','')}\n"
            f"Tên khách hàng: {c.get('name','')}\n"
            f"Số điện thoại: {c.get('phone','')}\n"
            f"Email: {c.get('email','')}\n"
            f"Ngày sinh: {c.get('birthday','')}\n"
            f"Địa chỉ: {c.get('address','')}\n"
            f"Ngày tạo: {c.get('created_at','')}\n"
            f"Lần mua gần nhất: {c.get('last_purchase','')}\n"
            f"Số hóa đơn: {c.get('invoice_count',0)}\n\n"
            f"Ghi chú:\n{c.get('note','')}"
        )
        self.profile_text.setPlainText(text)


class StatCard(QFrame):
    def __init__(self, title, color):
        super().__init__()
        self.setMinimumHeight(88)
        self.setStyleSheet(f"""
            QFrame {{
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:13px;
                border-left:5px solid {color};
            }}
            QLabel#title {{ color:#64748B; font-size:11px; font-weight:900; border:none; }}
            QLabel#value {{ color:#172033; font-size:20px; font-weight:900; border:none; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        title_label = QLabel(title)
        title_label.setObjectName("title")
        self.value_label = QLabel("0")
        self.value_label.setObjectName("value")
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)


class CustomersPage(QWidget):
    COLUMNS = [
        ("customer_code", "Mã KH"),
        ("name", "Tên khách hàng"),
        ("phone", "SĐT"),
        ("member_tier", "Hạng"),
        ("points", "Điểm"),
        ("invoice_count", "Hóa đơn"),
        ("total_spent", "Tổng đã mua"),
        ("last_purchase", "Lần mua cuối"),
    ]

    def __init__(self):
        super().__init__()
        self.customers = []
        self.setObjectName("customersCRM")
        self.setStyleSheet("""
            QWidget#customersCRM { background:#F5F7FB; color:#0F172A; }
            QFrame#filterCard, QFrame#tableCard {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLineEdit, QComboBox {
                background:#FFFFFF; border:1px solid #CBD5E1; border-radius:9px;
                padding:7px 10px; min-height:34px;
            }
            QPushButton {
                min-height:38px; border-radius:9px; padding:8px 13px;
                font-size:12px; font-weight:900;
            }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8; }
            QPushButton#success { background:#059669; color:#FFFFFF; border:1px solid #047857; }
            QPushButton#secondary { background:#FFFFFF; color:#334155; border:1px solid #CBD5E1; }
            QPushButton#danger { background:#FFF1F2; color:#BE123C; border:1px solid #FECDD3; }
            QTableWidget {
                background:#FFFFFF; border:none; gridline-color:#E2E8F0;
                alternate-background-color:#F8FAFC; selection-background-color:#DBEAFE;
            }
            QHeaderView::section {
                background:#EFF6FF; color:#334155; padding:10px 7px;
                border:none; border-bottom:1px solid #CBD5E1; font-weight:900;
            }
            QLabel#result { color:#64748B; font-size:11px; font-weight:800; }
        """)
        self._build()
        self.load_customers()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 18)
        root.setSpacing(11)

        actions = QHBoxLayout()
        actions.addStretch()
        export_btn = QPushButton("Xuất Excel")
        export_btn.setObjectName("success")
        export_btn.clicked.connect(self.export_excel)
        actions.addWidget(export_btn)
        add_btn = QPushButton("Thêm khách hàng")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_customer_dialog)
        actions.addWidget(add_btn)
        root.addLayout(actions)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.card_total = StatCard("Tổng khách hàng", "#2563EB")
        self.card_vip = StatCard("Khách VIP", "#7C3AED")
        self.card_spent = StatCard("Tổng doanh thu khách", "#059669")
        self.card_profit = StatCard("Tổng lợi nhuận", "#F59E0B")
        for card in (self.card_total, self.card_vip, self.card_spent, self.card_profit):
            stats.addWidget(card)
        root.addLayout(stats)

        filter_card = QFrame()
        filter_card.setObjectName("filterCard")
        filters = QHBoxLayout(filter_card)
        filters.setContentsMargins(14, 12, 14, 12)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm tên, SĐT, mã khách hoặc email...")
        self.search_input.returnPressed.connect(self.load_customers)
        filters.addWidget(self.search_input, 1)

        self.tier_filter = QComboBox()
        self.tier_filter.addItem("Tất cả hạng", "")
        for tier, _threshold in DEFAULT_TIERS:
            self.tier_filter.addItem(tier, tier)
        filters.addWidget(self.tier_filter)

        self.inactive_filter = QComboBox()
        self.inactive_filter.addItem("Tất cả khách", 0)
        self.inactive_filter.addItem("Chưa mua 30 ngày", 30)
        self.inactive_filter.addItem("Chưa mua 60 ngày", 60)
        self.inactive_filter.addItem("Chưa mua 90 ngày", 90)
        filters.addWidget(self.inactive_filter)

        search_btn = QPushButton("Lọc khách hàng")
        search_btn.setObjectName("primary")
        search_btn.clicked.connect(self.load_customers)
        filters.addWidget(search_btn)
        root.addWidget(filter_card)

        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.setContentsMargins(14, 10, 14, 8)
        self.result_label = QLabel("0 khách hàng")
        self.result_label.setObjectName("result")
        top.addWidget(self.result_label)
        top.addStretch()
        top.addWidget(QLabel("Nhấp đúp để xem hồ sơ và lịch sử mua hàng"))
        table_layout.addLayout(top)

        self.table = QTableWidget(0, len(self.COLUMNS) + 1)
        self.table.setHorizontalHeaderLabels(
            [label for _, label in self.COLUMNS] + ["Thao tác"]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.doubleClicked.connect(self.view_selected)
        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

    def render_stats(self):
        stats = customer_stats()
        self.card_total.value_label.setText(f"{stats['total']:,}")
        self.card_vip.value_label.setText(f"{stats['vip']:,}")
        self.card_spent.value_label.setText(money(stats["spent"]))
        self.card_profit.value_label.setText(money(stats["profit"]))

    def load_customers(self):
        try:
            self.render_stats()
            self.customers = list_customers(
                self.search_input.text().strip(),
                self.tier_filter.currentData() or "",
                int(self.inactive_filter.currentData() or 0),
            )
            self.result_label.setText(f"{len(self.customers):,} khách hàng")
            self.table.setRowCount(len(self.customers))
            for row_index, customer in enumerate(self.customers):
                for col_index, (key, _label) in enumerate(self.COLUMNS):
                    value = customer.get(key, "")
                    if key == "total_spent":
                        value = money(value)
                    elif key in ("points", "invoice_count"):
                        value = f"{float(value or 0):,.0f}"
                    item = QTableWidgetItem(str(value or ""))
                    if key in ("points", "invoice_count", "total_spent"):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.table.setItem(row_index, col_index, item)
                self.table.setCellWidget(
                    row_index, len(self.COLUMNS), self.action_buttons(customer)
                )

            header = self.table.horizontalHeader()
            for col in range(len(self.COLUMNS)):
                header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.Stretch)
            header.setSectionResizeMode(len(self.COLUMNS), QHeaderView.Fixed)
            self.table.setColumnWidth(len(self.COLUMNS), 320)
        except Exception as exc:
            QMessageBox.critical(self, "Không tải được khách hàng", str(exc))

    def selected_customer(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.customers):
            return None
        return self.customers[row]

    def view_selected(self):
        customer = self.selected_customer()
        if customer:
            CustomerDetailDialog(customer, self).exec()

    def action_buttons(self, customer):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        view_btn = QPushButton("Hồ sơ")
        view_btn.setObjectName("primary")
        view_btn.clicked.connect(lambda: CustomerDetailDialog(customer, self).exec())
        edit_btn = QPushButton("Sửa")
        edit_btn.setObjectName("secondary")
        edit_btn.clicked.connect(lambda: self.edit_customer_dialog(customer))
        reset_btn = QPushButton("Reset điểm")
        reset_btn.setObjectName("success")
        reset_btn.clicked.connect(lambda: self.reset_points(customer))

        layout.addWidget(view_btn)
        layout.addWidget(edit_btn)
        layout.addWidget(reset_btn)
        return container

    def add_customer_dialog(self):
        dialog = CustomerDialog(self)
        if dialog.exec() == QDialog.Accepted:
            try:
                data = dialog.data()
                create_customer(**data)
                self.load_customers()
                QMessageBox.information(self, "Thành công", "Đã thêm khách hàng.")
            except Exception as exc:
                QMessageBox.critical(self, "Không thêm được", str(exc))

    def edit_customer_dialog(self, customer):
        current = get_customer(customer["id"]) or customer
        dialog = CustomerDialog(self, current)
        if dialog.exec() == QDialog.Accepted:
            try:
                data = dialog.data()
                update_customer(customer["id"], **data)
                self.load_customers()
                QMessageBox.information(self, "Thành công", "Đã cập nhật khách hàng.")
            except Exception as exc:
                QMessageBox.critical(self, "Không cập nhật được", str(exc))

    def reset_points(self, customer):
        if QMessageBox.question(
            self,
            "Xác nhận",
            f"Đưa điểm của {customer.get('name','')} về 0?",
        ) == QMessageBox.Yes:
            try:
                reset_customer_points(customer["id"])
                self.load_customers()
            except Exception as exc:
                QMessageBox.critical(self, "Không reset được điểm", str(exc))

    def export_excel(self):
        if not self.customers:
            QMessageBox.information(self, "Thông báo", "Không có khách hàng để xuất.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất danh sách khách hàng",
            "danh_sach_khach_hang.xlsx",
            "Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_customers_excel(self.customers, path)
            QMessageBox.information(self, "Thành công", f"Đã xuất file:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được", str(exc))
