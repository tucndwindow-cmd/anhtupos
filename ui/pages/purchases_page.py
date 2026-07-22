from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QComboBox,
    QDoubleSpinBox, QFrame, QGridLayout
)

from services.purchase_service import list_products, list_suppliers, make_purchase, money


class PurchasesPage(QWidget):
    COLUMNS = ["Sản phẩm", "Số lượng", "Giá nhập", "Thành tiền"]

    def __init__(self):
        super().__init__()
        self.items = []
        self.products = []
        self.suppliers = []
        self.current_product = None
        self.setObjectName("purchasesPage")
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
        self.refresh_data()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        top = QHBoxLayout()
        self.supplier_box = QComboBox()
        self.supplier_box.setMinimumWidth(250)
        top.addWidget(QLabel("Nhà cung cấp:"))
        top.addWidget(self.supplier_box)
        top.addStretch()
        refresh_btn = QPushButton("Làm mới dữ liệu")
        refresh_btn.setObjectName("secondary")
        refresh_btn.clicked.connect(self.refresh_data)
        top.addWidget(refresh_btn)
        layout.addLayout(top)

        search_box = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm sản phẩm theo tên, SKU hoặc mã vạch...")
        self.search_input.returnPressed.connect(self.search_products)
        search_box.addWidget(self.search_input, stretch=1)

        search_btn = QPushButton("Tìm")
        search_btn.setObjectName("secondary")
        search_btn.clicked.connect(self.search_products)
        search_box.addWidget(search_btn)
        layout.addLayout(search_box)

        self.product_table = QTableWidget(0, 5)
        self.product_table.setHorizontalHeaderLabels(["Tên", "SKU", "Tồn", "Giá nhập", "ĐVT"])
        self.product_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 5):
            self.product_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.product_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.product_table.setAlternatingRowColors(True)
        self.product_table.verticalHeader().setVisible(False)
        self.product_table.verticalHeader().setDefaultSectionSize(52)
        self.product_table.verticalHeader().setMinimumSectionSize(52)
        self.product_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.product_table.doubleClicked.connect(self.pick_selected_product)
        layout.addWidget(self.product_table, stretch=1)

        add_panel = QFrame()
        add_panel.setObjectName("addPanel")
        add_panel.setStyleSheet("""
            QFrame#addPanel {
                background:#FFFFFF;
                border:1px solid #DDE7F3;
                border-radius:16px;
                padding:14px;
            }
            QLabel#selectedProduct {
                color:#0F172A;
                font-size:15px;
                font-weight:900;
                background:#F8FAFC;
                border:1px solid #E2E8F0;
                border-radius:10px;
                padding:10px 12px;
            }
            QLabel#fieldLabel {
                color:#334155;
                font-size:13px;
                font-weight:800;
            }
            QDoubleSpinBox {
                background:#FFFFFF;
                color:#0F172A;
                border:1px solid #94A3B8;
                border-radius:10px;
                padding:8px 10px;
                min-height:36px;
                font-size:14px;
                font-weight:700;
            }
            QPushButton#primary {
                background:#2563EB;
                color:#FFFFFF;
                border:1px solid #1D4ED8;
                border-radius:10px;
                padding:11px 18px;
                font-size:14px;
                font-weight:900;
                min-width:150px;
            }
            QPushButton#primary:hover {
                background:#1D4ED8;
            }
        """)
        add_lay = QGridLayout(add_panel)
        add_lay.setContentsMargins(14, 12, 14, 12)
        add_lay.setHorizontalSpacing(12)
        add_lay.setVerticalSpacing(8)

        self.selected_label = QLabel("Chưa chọn sản phẩm")
        self.selected_label.setObjectName("selectedProduct")
        self.selected_label.setMinimumHeight(58)
        self.selected_label.setWordWrap(False)
        add_lay.addWidget(self.selected_label, 0, 0, 2, 1)

        qty_label = QLabel("Số lượng")
        qty_label.setObjectName("fieldLabel")
        add_lay.addWidget(qty_label, 0, 1)

        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setMaximum(999999)
        self.qty_spin.setDecimals(2)
        self.qty_spin.setValue(1)
        self.qty_spin.setFixedSize(150, 48)
        add_lay.addWidget(self.qty_spin, 1, 1)

        cost_label = QLabel("Giá nhập")
        cost_label.setObjectName("fieldLabel")
        add_lay.addWidget(cost_label, 0, 2)

        self.cost_spin = QDoubleSpinBox()
        self.cost_spin.setMaximum(999999999)
        self.cost_spin.setDecimals(0)
        self.cost_spin.setSingleStep(1000)
        self.cost_spin.setFixedSize(190, 48)
        add_lay.addWidget(self.cost_spin, 1, 2)

        add_btn = QPushButton("Thêm vào phiếu")
        add_btn.setObjectName("primary")
        add_btn.setFixedSize(190, 48)
        add_btn.clicked.connect(self.add_item)
        add_lay.addWidget(add_btn, 1, 3)

        add_lay.setColumnStretch(0, 1)
        add_lay.setColumnMinimumWidth(1, 150)
        add_lay.setColumnMinimumWidth(2, 190)
        add_lay.setColumnMinimumWidth(3, 190)
        add_lay.setAlignment(qty_label, Qt.AlignLeft | Qt.AlignBottom)
        add_lay.setAlignment(cost_label, Qt.AlignLeft | Qt.AlignBottom)
        layout.addWidget(add_panel)

        self.cart_table = QTableWidget(0, len(self.COLUMNS))
        self.cart_table.setHorizontalHeaderLabels(self.COLUMNS)
        self.cart_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, len(self.COLUMNS)):
            self.cart_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.cart_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cart_table.setAlternatingRowColors(True)
        self.cart_table.verticalHeader().setVisible(False)
        self.cart_table.verticalHeader().setDefaultSectionSize(52)
        self.cart_table.verticalHeader().setMinimumSectionSize(52)
        self.cart_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.cart_table, stretch=1)

        bottom = QHBoxLayout()
        self.total_label = QLabel("Tổng phiếu: 0 đ")
        self.total_label.setStyleSheet("font-size: 20px; font-weight: 800; color:#2563EB;")
        bottom.addWidget(self.total_label)
        bottom.addStretch()

        remove_btn = QPushButton("Xóa dòng")
        remove_btn.setObjectName("danger")
        remove_btn.clicked.connect(self.remove_selected_item)
        bottom.addWidget(remove_btn)

        clear_btn = QPushButton("Xóa phiếu")
        clear_btn.setObjectName("secondary")
        clear_btn.clicked.connect(self.clear_items)
        bottom.addWidget(clear_btn)

        save_btn = QPushButton("Lưu phiếu nhập")
        save_btn.setObjectName("success")
        save_btn.clicked.connect(self.save_purchase)
        bottom.addWidget(save_btn)
        layout.addLayout(bottom)

    def refresh_data(self):
        self.suppliers = list_suppliers()
        self.supplier_box.clear()
        for supplier in self.suppliers:
            self.supplier_box.addItem(supplier["name"], supplier)
        self.search_products()

    def search_products(self):
        keyword = self.search_input.text().strip()
        self.products = list_products(keyword, limit=300)
        self.product_table.setRowCount(len(self.products))
        for row, p in enumerate(self.products):
            values = [
                p.get("name", ""),
                p.get("sku", ""),
                str(p.get("stock", 0)),
                money(p.get("cost_price", 0)),
                p.get("unit", ""),
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col in (2, 3):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.product_table.setItem(row, col, item)

    def pick_selected_product(self):
        row = self.product_table.currentRow()
        if row < 0 or row >= len(self.products):
            return
        self.current_product = self.products[row]
        self.selected_label.setText(f"Đã chọn: {self.current_product['name']}  |  SKU: {self.current_product.get('sku','')}  |  Tồn: {self.current_product.get('stock',0)} {self.current_product.get('unit','')}")
        try:
            self.cost_spin.setValue(float(self.current_product.get("cost_price", 0) or 0))
        except Exception:
            self.cost_spin.setValue(0)
        self.qty_spin.setFocus()

    def add_item(self):
        if not self.current_product:
            self.pick_selected_product()
        if not self.current_product:
            QMessageBox.warning(self, "Chưa chọn sản phẩm", "Vui lòng chọn sản phẩm cần nhập.")
            return
        qty = self.qty_spin.value()
        cost = self.cost_spin.value()
        if qty <= 0:
            QMessageBox.warning(self, "Sai số lượng", "Số lượng phải lớn hơn 0.")
            return
        self.items.append({
            "product_id": self.current_product["id"],
            "product_name": self.current_product["name"],
            "quantity": qty,
            "cost_price": cost,
        })
        self.render_items()

    def render_items(self):
        self.cart_table.setRowCount(len(self.items))
        total = 0
        for row, item in enumerate(self.items):
            subtotal = float(item["quantity"]) * float(item["cost_price"])
            total += subtotal
            values = [item["product_name"], item["quantity"], money(item["cost_price"]), money(subtotal)]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col > 0:
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.cart_table.setItem(row, col, cell)
        self.total_label.setText(f"Tổng phiếu: {money(total)}")

    def remove_selected_item(self):
        row = self.cart_table.currentRow()
        if row < 0:
            return
        self.items.pop(row)
        self.render_items()

    def clear_items(self):
        if not self.items:
            return
        if QMessageBox.question(self, "Xác nhận", "Xóa toàn bộ phiếu nhập hiện tại?") == QMessageBox.Yes:
            self.items = []
            self.render_items()

    def save_purchase(self):
        supplier = self.supplier_box.currentData()
        try:
            number = make_purchase(supplier, self.items)
            QMessageBox.information(self, "Thành công", f"Đã lưu phiếu nhập {number}")
            self.items = []
            self.render_items()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi", str(exc))
