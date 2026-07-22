from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox, QTextEdit, QFrame, QSpinBox,
    QComboBox, QTabWidget, QFileDialog, QAbstractItemView,
)

from services.supplier_service import (
    list_suppliers, get_supplier, create_supplier, update_supplier,
    delete_supplier, supplier_stats, supplier_purchase_history,
    supplier_debt_history, supplier_payment_history, export_suppliers_excel,
)
from ui.ui_polish import apply_dialog_readability


def money(value):
    try:
        return f"{float(value or 0):,.0f} đ"
    except Exception:
        return "0 đ"


class SupplierDialog(QDialog):
    def __init__(self, parent=None, supplier=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.supplier = supplier or {}
        self.setWindowTitle("Thông tin nhà cung cấp")
        self.resize(630, 610)
        self.setMinimumSize(590, 550)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QLabel { color:#334155; font-weight:700; }
            QLineEdit, QTextEdit, QSpinBox {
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
        title = QLabel("HỒ SƠ NHÀ CUNG CẤP")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setVerticalSpacing(11)
        self.name_input = QLineEdit()
        self.contact_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.email_input = QLineEdit()
        self.tax_input = QLineEdit()
        self.address_input = QLineEdit()
        self.rating_input = QSpinBox()
        self.rating_input.setRange(1, 5)
        self.rating_input.setSuffix(" sao")
        self.terms_input = QSpinBox()
        self.terms_input.setRange(0, 365)
        self.terms_input.setSuffix(" ngày")
        self.note_input = QTextEdit()
        self.note_input.setMaximumHeight(90)

        form.addRow("Tên nhà cung cấp *", self.name_input)
        form.addRow("Người liên hệ", self.contact_input)
        form.addRow("Số điện thoại", self.phone_input)
        form.addRow("Email", self.email_input)
        form.addRow("Mã số thuế", self.tax_input)
        form.addRow("Địa chỉ", self.address_input)
        form.addRow("Đánh giá", self.rating_input)
        form.addRow("Hạn thanh toán", self.terms_input)
        form.addRow("Ghi chú", self.note_input)
        layout.addLayout(form)

        hint = QLabel(
            "Hạn thanh toán được dùng để tự xác định công nợ đến hạn và quá hạn."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748B;font-weight:600;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu nhà cung cấp")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load(self):
        s = self.supplier
        self.name_input.setText(str(s.get("name", "") or ""))
        self.contact_input.setText(str(s.get("contact_person", "") or ""))
        self.phone_input.setText(str(s.get("phone", "") or ""))
        self.email_input.setText(str(s.get("email", "") or ""))
        self.tax_input.setText(str(s.get("tax_code", "") or ""))
        self.address_input.setText(str(s.get("address", "") or ""))
        self.rating_input.setValue(int(s.get("rating", 3) or 3))
        self.terms_input.setValue(int(s.get("payment_terms_days", 30) or 0))
        self.note_input.setPlainText(str(s.get("note", "") or ""))

    def accept(self):
        if not self.name_input.text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập tên nhà cung cấp.")
            return
        super().accept()

    def data(self):
        return {
            "name": self.name_input.text().strip(),
            "contact_person": self.contact_input.text().strip(),
            "phone": self.phone_input.text().strip(),
            "email": self.email_input.text().strip(),
            "tax_code": self.tax_input.text().strip(),
            "address": self.address_input.text().strip(),
            "rating": self.rating_input.value(),
            "payment_terms_days": self.terms_input.value(),
            "note": self.note_input.toPlainText().strip(),
        }


class SupplierDetailDialog(QDialog):
    def __init__(self, supplier, parent=None):
        super().__init__(parent)
        self.supplier = get_supplier(supplier["id"]) or supplier
        self.setWindowTitle(f"Hồ sơ nhà cung cấp - {self.supplier.get('name','')}")
        self.resize(980, 700)
        self.setMinimumSize(850, 600)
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
        name = QLabel(self.supplier.get("name", ""))
        name.setObjectName("name")
        meta = QLabel(
            f"{self.supplier.get('supplier_code','')} • "
            f"{self.supplier.get('contact_person') or 'Chưa có người liên hệ'} • "
            f"{int(self.supplier.get('rating',3))} sao"
        )
        meta.setObjectName("meta")
        info.addWidget(name)
        info.addWidget(meta)
        card_layout.addLayout(info, 1)

        for title, value in [
            ("Tổng đã nhập", money(self.supplier.get("total_purchase", 0))),
            ("Phiếu nhập", f"{int(self.supplier.get('purchase_count',0)):,}"),
            ("Công nợ", money(self.supplier.get("debt_remaining", 0))),
            ("Quá hạn", money(self.supplier.get("overdue_amount", 0))),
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
        self.debt_table = QTableWidget()
        self.payment_table = QTableWidget()
        self.profile_text = QTextEdit()
        self.profile_text.setReadOnly(True)
        tabs.addTab(self.purchase_table, "Lịch sử nhập hàng")
        tabs.addTab(self.debt_table, "Công nợ")
        tabs.addTab(self.payment_table, "Lịch sử thanh toán")
        tabs.addTab(self.profile_text, "Thông tin liên hệ")
        root.addWidget(tabs, 1)

        self._load_purchases()
        self._load_debts()
        self._load_payments()
        self._load_profile()

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Đóng")
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    @staticmethod
    def _setup_table(table, headers, rows):
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setRowCount(len(rows))
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                table.setItem(r, c, QTableWidgetItem(str(value)))
        header = table.horizontalHeader()
        for col in range(len(headers)):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        if headers:
            header.setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)

    def _load_purchases(self):
        rows = supplier_purchase_history(self.supplier["id"])
        values = [
            [
                row.get("purchase_number", ""),
                row.get("created_at", ""),
                money(row.get("total_amount", 0)),
            ]
            for row in rows
        ]
        self._setup_table(
            self.purchase_table,
            ["Mã phiếu nhập", "Thời gian", "Tổng tiền"],
            values,
        )

    def _load_debts(self):
        rows = supplier_debt_history(self.supplier["id"])
        values = [
            [
                row.get("purchase_number", ""),
                row.get("created_at", ""),
                row.get("due_date", ""),
                money(row.get("total_amount", 0)),
                money(row.get("paid_amount", 0)),
                money(row.get("remaining_amount", 0)),
                "Quá hạn"
                if float(row.get("remaining_amount", 0) or 0) > 0
                and str(row.get("due_date", "")) < __import__("datetime").date.today().isoformat()
                else "Đang mở"
                if float(row.get("remaining_amount", 0) or 0) > 0
                else "Đã thanh toán",
            ]
            for row in rows
        ]
        self._setup_table(
            self.debt_table,
            ["Tham chiếu", "Ngày tạo", "Hạn trả", "Tổng nợ", "Đã trả", "Còn lại", "Trạng thái"],
            values,
        )

    def _load_payments(self):
        rows = supplier_payment_history(self.supplier["id"])
        values = [
            [
                row.get("created_at", ""),
                row.get("purchase_number", ""),
                money(row.get("amount", 0)),
                row.get("payment_method", ""),
                row.get("note", ""),
            ]
            for row in rows
        ]
        self._setup_table(
            self.payment_table,
            ["Thời gian", "Tham chiếu", "Số tiền", "Phương thức", "Ghi chú"],
            values,
        )

    def _load_profile(self):
        s = self.supplier
        self.profile_text.setPlainText(
            f"Mã nhà cung cấp: {s.get('supplier_code','')}\n"
            f"Tên nhà cung cấp: {s.get('name','')}\n"
            f"Người liên hệ: {s.get('contact_person','')}\n"
            f"Số điện thoại: {s.get('phone','')}\n"
            f"Email: {s.get('email','')}\n"
            f"Mã số thuế: {s.get('tax_code','')}\n"
            f"Địa chỉ: {s.get('address','')}\n"
            f"Đánh giá: {s.get('rating',3)} sao\n"
            f"Hạn thanh toán: {s.get('payment_terms_days',30)} ngày\n"
            f"Ngày tạo: {s.get('created_at','')}\n"
            f"Lần nhập gần nhất: {s.get('last_purchase','')}\n\n"
            f"Ghi chú:\n{s.get('note','')}"
        )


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
            QLabel#value {{ color:#172033; font-size:19px; font-weight:900; border:none; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        label = QLabel(title)
        label.setObjectName("title")
        self.value_label = QLabel("0")
        self.value_label.setObjectName("value")
        layout.addWidget(label)
        layout.addWidget(self.value_label)


class SuppliersPage(QWidget):
    COLUMNS = [
        ("supplier_code", "Mã NCC"),
        ("name", "Tên nhà cung cấp"),
        ("contact_person", "Người liên hệ"),
        ("rating", "Đánh giá"),
        ("purchase_count", "Phiếu nhập"),
        ("total_purchase", "Tổng đã nhập"),
        ("debt_remaining", "Công nợ"),
        ("overdue_amount", "Quá hạn"),
        ("last_purchase", "Lần nhập cuối"),
    ]

    def __init__(self):
        super().__init__()
        self.suppliers = []
        self.setObjectName("suppliersPro")
        self.setStyleSheet("""
            QWidget#suppliersPro { background:#F5F7FB; color:#0F172A; }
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
        self.load_suppliers()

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
        add_btn = QPushButton("Thêm nhà cung cấp")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_supplier_dialog)
        actions.addWidget(add_btn)
        root.addLayout(actions)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.card_total = StatCard("Tổng nhà cung cấp", "#2563EB")
        self.card_purchase = StatCard("Tổng đã nhập", "#059669")
        self.card_debt = StatCard("Công nợ còn lại", "#F59E0B")
        self.card_overdue = StatCard("Nợ quá hạn", "#DC2626")
        for card in (self.card_total, self.card_purchase, self.card_debt, self.card_overdue):
            stats.addWidget(card)
        root.addLayout(stats)

        filter_card = QFrame()
        filter_card.setObjectName("filterCard")
        filters = QHBoxLayout(filter_card)
        filters.setContentsMargins(14, 12, 14, 12)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Tìm tên, mã NCC, SĐT, email, MST hoặc địa chỉ..."
        )
        self.search_input.returnPressed.connect(self.load_suppliers)
        filters.addWidget(self.search_input, 1)

        self.debt_filter = QComboBox()
        self.debt_filter.addItem("Tất cả công nợ", "")
        self.debt_filter.addItem("Đang còn nợ", "open")
        self.debt_filter.addItem("Nợ quá hạn", "overdue")
        self.debt_filter.addItem("Không còn nợ", "none")
        filters.addWidget(self.debt_filter)

        self.rating_filter = QComboBox()
        self.rating_filter.addItem("Tất cả đánh giá", 0)
        for rating in range(5, 0, -1):
            self.rating_filter.addItem(f"Từ {rating} sao", rating)
        filters.addWidget(self.rating_filter)

        self.inactive_filter = QComboBox()
        self.inactive_filter.addItem("Tất cả NCC", 0)
        self.inactive_filter.addItem("Chưa nhập 30 ngày", 30)
        self.inactive_filter.addItem("Chưa nhập 60 ngày", 60)
        self.inactive_filter.addItem("Chưa nhập 90 ngày", 90)
        filters.addWidget(self.inactive_filter)

        filter_btn = QPushButton("Lọc nhà cung cấp")
        filter_btn.setObjectName("primary")
        filter_btn.clicked.connect(self.load_suppliers)
        filters.addWidget(filter_btn)
        root.addWidget(filter_card)

        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.setContentsMargins(14, 10, 14, 8)
        self.result_label = QLabel("0 nhà cung cấp")
        self.result_label.setObjectName("result")
        top.addWidget(self.result_label)
        top.addStretch()
        top.addWidget(QLabel("Nhấp đúp để xem hồ sơ, nhập hàng và công nợ"))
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
        stats = supplier_stats()
        self.card_total.value_label.setText(f"{stats['total']:,}")
        self.card_purchase.value_label.setText(money(stats["total_purchase"]))
        self.card_debt.value_label.setText(money(stats["debt_remaining"]))
        self.card_overdue.value_label.setText(money(stats["overdue"]))

    def load_suppliers(self):
        try:
            self.render_stats()
            self.suppliers = list_suppliers(
                self.search_input.text().strip(),
                self.debt_filter.currentData() or "",
                int(self.rating_filter.currentData() or 0),
                int(self.inactive_filter.currentData() or 0),
            )
            self.result_label.setText(f"{len(self.suppliers):,} nhà cung cấp")
            self.table.setRowCount(len(self.suppliers))
            for row_index, supplier in enumerate(self.suppliers):
                for col_index, (key, _label) in enumerate(self.COLUMNS):
                    value = supplier.get(key, "")
                    if key in ("total_purchase", "debt_remaining", "overdue_amount"):
                        value = money(value)
                    elif key == "rating":
                        value = "★" * int(value or 0)
                    elif key == "purchase_count":
                        value = f"{int(value or 0):,}"
                    item = QTableWidgetItem(str(value or ""))
                    if key in (
                        "purchase_count", "total_purchase",
                        "debt_remaining", "overdue_amount",
                    ):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.table.setItem(row_index, col_index, item)
                self.table.setCellWidget(
                    row_index, len(self.COLUMNS), self.action_buttons(supplier)
                )

            header = self.table.horizontalHeader()
            for col in range(len(self.COLUMNS)):
                header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.Stretch)
            header.setSectionResizeMode(len(self.COLUMNS), QHeaderView.Fixed)
            self.table.setColumnWidth(len(self.COLUMNS), 210)
        except Exception as exc:
            QMessageBox.critical(self, "Không tải được nhà cung cấp", str(exc))

    def selected_supplier(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.suppliers):
            return None
        return self.suppliers[row]

    def view_selected(self):
        supplier = self.selected_supplier()
        if supplier:
            SupplierDetailDialog(supplier, self).exec()

    def action_buttons(self, supplier):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)
        view_btn = QPushButton("Hồ sơ")
        view_btn.setObjectName("primary")
        view_btn.clicked.connect(lambda: SupplierDetailDialog(supplier, self).exec())
        edit_btn = QPushButton("Sửa")
        edit_btn.setObjectName("secondary")
        edit_btn.clicked.connect(lambda: self.edit_supplier_dialog(supplier))
        layout.addWidget(view_btn)
        layout.addWidget(edit_btn)
        return container

    def add_supplier_dialog(self):
        dialog = SupplierDialog(self)
        if dialog.exec() == QDialog.Accepted:
            try:
                create_supplier(**dialog.data())
                self.load_suppliers()
                QMessageBox.information(self, "Thành công", "Đã thêm nhà cung cấp.")
            except Exception as exc:
                QMessageBox.critical(self, "Không thêm được", str(exc))

    def edit_supplier_dialog(self, supplier):
        current = get_supplier(supplier["id"]) or supplier
        dialog = SupplierDialog(self, current)
        if dialog.exec() == QDialog.Accepted:
            try:
                update_supplier(supplier["id"], **dialog.data())
                self.load_suppliers()
                QMessageBox.information(self, "Thành công", "Đã cập nhật nhà cung cấp.")
            except Exception as exc:
                QMessageBox.critical(self, "Không cập nhật được", str(exc))

    def export_excel(self):
        if not self.suppliers:
            QMessageBox.information(self, "Thông báo", "Không có dữ liệu để xuất.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất danh sách nhà cung cấp",
            "danh_sach_nha_cung_cap.xlsx",
            "Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_suppliers_excel(self.suppliers, path)
            QMessageBox.information(self, "Thành công", f"Đã xuất file:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được", str(exc))
