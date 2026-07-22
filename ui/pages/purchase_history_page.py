from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QDialog, QTextEdit
)

from services.purchase_service import list_purchases, purchase_items, delete_purchase_with_stock_restore, purchase_stats, money

from services.auth_service import has_permission
from ui.ui_polish import apply_dialog_readability


class PurchaseDetailDialog(QDialog):
    def __init__(self, parent, purchase):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.purchase = purchase
        self.setWindowTitle(f"Chi tiết phiếu {purchase['purchase_number']}")
        self.resize(720, 520)
        self.setStyleSheet("QDialog{background:#F8FAFC;} QLabel{font-size:13px;} QTableWidget{background:white;}")
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        title = QLabel(f"PHIẾU NHẬP {self.purchase['purchase_number']}")
        title.setStyleSheet("font-size:20px;font-weight:800;color:#0F172A;")
        layout.addWidget(title)
        layout.addWidget(QLabel(f"Nhà cung cấp: {self.purchase.get('supplier_name','')}"))
        layout.addWidget(QLabel(f"Thời gian: {self.purchase.get('created_at','')}"))

        items = purchase_items(self.purchase["id"])
        table = QTableWidget(len(items), 4)
        table.setHorizontalHeaderLabels(["Sản phẩm", "SL", "Giá nhập", "Thành tiền"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1,4):
            table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        total = 0
        for row, item in enumerate(items):
            total += float(item.get("subtotal", 0) or 0)
            values = [item["product_name"], item["quantity"], money(item["cost_price"]), money(item["subtotal"])]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col > 0:
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(row, col, cell)
        layout.addWidget(table, stretch=1)
        total_label = QLabel(f"Tổng tiền: {money(total)}")
        total_label.setStyleSheet("font-size:18px;font-weight:800;color:#2563EB;")
        layout.addWidget(total_label)

        close = QPushButton("Đóng")
        close.clicked.connect(self.accept)
        layout.addWidget(close)


class PurchaseHistoryPage(QWidget):
    COLUMNS = ["Mã phiếu", "Thời gian", "Nhà cung cấp", "Tổng tiền"]

    def __init__(self):
        super().__init__()
        self.purchases = []
        self.setObjectName("purchaseHistoryPage")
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
        self.load_purchases()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.addStretch()
        refresh_btn = QPushButton("Làm mới")
        refresh_btn.setObjectName("secondary")
        refresh_btn.clicked.connect(self.load_purchases)
        header.addWidget(refresh_btn)
        layout.addLayout(header)

        stat = QHBoxLayout()
        self.count_label = QLabel("Phiếu nhập: 0")
        self.total_label = QLabel("Tổng nhập: 0 đ")
        self.items_label = QLabel("Dòng hàng: 0")
        for lbl in [self.count_label, self.total_label, self.items_label]:
            box = QLabel(lbl.text())
            box.setStyleSheet("background:white; border:1px solid #E2E8F0; border-radius:12px; padding:14px; font-weight:700;")
            stat.addWidget(box)
            if lbl is self.count_label:
                self.count_label = box
            elif lbl is self.total_label:
                self.total_label = box
            else:
                self.items_label = box
        layout.addLayout(stat)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 170)
        self.table.setColumnWidth(3, 140)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.verticalHeader().setMinimumSectionSize(54)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.view_selected)
        layout.addWidget(self.table, stretch=1)

        actions = QHBoxLayout()
        actions.addStretch()
        view = QPushButton("Xem chi tiết")
        view.setObjectName("primary")
        view.clicked.connect(self.view_selected)
        actions.addWidget(view)
        delete = QPushButton("Xóa phiếu + hoàn kho")
        delete.setObjectName("danger")
        delete.clicked.connect(self.delete_selected)
        delete.setVisible(has_permission("delete_purchase"))
        actions.addWidget(delete)
        layout.addLayout(actions)

    def load_purchases(self):
        self.purchases = list_purchases(1000)
        self.table.setRowCount(len(self.purchases))
        for row, p in enumerate(self.purchases):
            values = [p.get("purchase_number", ""), p.get("created_at", ""), p.get("supplier_name", ""), money(p.get("total_amount", 0))]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col == 3:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, col, item)
        stats = purchase_stats()
        self.count_label.setText(f"Phiếu nhập: {stats['orders']}")
        self.total_label.setText(f"Tổng nhập: {money(stats['total'])}")
        self.items_label.setText(f"Dòng hàng: {stats['items']}")

    def _selected_purchase(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.purchases):
            return None
        return self.purchases[row]

    def view_selected(self):
        purchase = self._selected_purchase()
        if not purchase:
            return
        dlg = PurchaseDetailDialog(self, purchase)
        dlg.exec()

    def delete_selected(self):
        if not has_permission("delete_purchase"):
            QMessageBox.warning(self, "Không có quyền", "Chỉ Admin mới được xóa phiếu nhập.")
            return
        purchase = self._selected_purchase()
        if not purchase:
            return
        ok = QMessageBox.question(
            self,
            "Xác nhận",
            f"Xóa phiếu {purchase['purchase_number']} và hoàn lại tồn kho?",
        )
        if ok != QMessageBox.Yes:
            return
        try:
            delete_purchase_with_stock_restore(purchase["id"])
            QMessageBox.information(self, "Thành công", "Đã xóa phiếu nhập và hoàn kho.")
            self.load_purchases()
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi", str(exc))
