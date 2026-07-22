import os
from datetime import datetime

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QFormLayout, QDoubleSpinBox, QDialogButtonBox, QCheckBox, QFileDialog,
    QFrame, QAbstractItemView, QComboBox, QDateEdit, QTabWidget
)

from services.inventory_service import (
    list_inventory,
    inventory_summary,
    set_product_stock,
    adjust_product_stock,
    set_min_stock,
    export_inventory_excel,
    list_inventory_movements, apply_stocktake, list_stocktakes,
    product_barcodes, add_product_barcode, delete_product_barcode,
    inventory_forecast_rows, list_inventory_movements_filtered,
    export_inventory_movements_excel,
)
from ui.ui_polish import apply_dialog_readability


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


def qty(value):
    try:
        n = float(value or 0)
        if n.is_integer():
            return str(int(n))
        return f"{n:,.2f}"
    except Exception:
        return "0"


class AdjustStockDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.product = product or {}
        self.setWindowTitle("Điều chỉnh tồn kho")
        self.resize(420, 260)
        self.setStyleSheet("""
            QWidget#productsPage, QWidget#inventoryPage { background:#F4F7FB; color:#0F172A; }
            QLabel#title { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#subtitle { color:#64748B; font-size:13px; }
            QLineEdit {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #CBD5E1; border-radius:11px;
                padding:10px 12px; min-height:34px; font-size:14px;
            }
            QLineEdit:focus { border:1px solid #2563EB; }
            QCheckBox { color:#0F172A; font-weight:700; spacing:8px; }
            QPushButton { border-radius:10px; padding:9px 14px; font-weight:900; min-height:36px; }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; }
            QPushButton#primary:hover { background:#1D4ED8; }
            QPushButton#success { background:#10B981; color:#FFFFFF; }
            QPushButton#warning { background:#F59E0B; color:#FFFFFF; }
            QPushButton#danger { background:#FEE2E2; color:#B91C1C; border:1px solid #FECACA; }
            QPushButton#secondary { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
            QPushButton#secondary:hover { background:#F8FAFC; border-color:#94A3B8; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #E2E8F0; border-radius:14px;
                gridline-color:#EEF2F7;
                selection-background-color:#DBEAFE;
                selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#F8FAFC; color:#475569;
                padding:10px; border:none; border-bottom:1px solid #E2E8F0;
                font-weight:900;
            }
            QTableWidget::item { padding:6px; }
        """)
        apply_dialog_readability(self)
        self._build()

    def _spin(self):
        spin = QDoubleSpinBox()
        spin.setRange(-999999999, 999999999)
        spin.setDecimals(2)
        spin.setSingleStep(1)
        return spin

    def _build(self):
        layout = QVBoxLayout(self)
        title = QLabel(f"{self.product.get('name', '')}")
        title.setStyleSheet("font-size: 18px; font-weight: 800;")
        layout.addWidget(title)

        current = QLabel(f"Tồn hiện tại: {qty(self.product.get('stock'))} {self.product.get('unit', '')}")
        current.setStyleSheet("color:#2563EB; font-size:14px;")
        layout.addWidget(current)

        form = QFormLayout()
        form.setSpacing(12)
        layout.addLayout(form)

        self.mode_set = QCheckBox("Nhập tồn kho mới trực tiếp")
        self.mode_set.setChecked(True)
        layout.addWidget(self.mode_set)

        self.new_stock = self._spin()
        self.new_stock.setValue(float(self.product.get("stock", 0) or 0))
        self.change_qty = self._spin()
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("VD: Kiểm kê, thất thoát, nhập bổ sung...")

        form.addRow("Tồn mới", self.new_stock)
        form.addRow("Hoặc +/- số lượng", self.change_qty)
        form.addRow("Ghi chú", self.reason)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        apply_dialog_readability(self)

    def result_data(self):
        return {
            "set_direct": self.mode_set.isChecked(),
            "new_stock": self.new_stock.value(),
            "change_qty": self.change_qty.value(),
            "reason": self.reason.text().strip(),
        }


class MinStockDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.product = product or {}
        self.setWindowTitle("Cài tồn tối thiểu")
        self.resize(380, 180)
        self.setStyleSheet("""
            QDialog { background: #F8FAFC; }
            QLabel { color:#0F172A; font-weight:600; }
            QDoubleSpinBox { background:white; border:1px solid #CBD5E1; border-radius:8px; padding:8px; }
            QPushButton { border-radius:8px; padding:9px 16px; font-weight:700; }
        """)
        apply_dialog_readability(self)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{self.product.get('name', '')}"))
        form = QFormLayout()
        layout.addLayout(form)
        self.min_spin = QDoubleSpinBox()
        self.min_spin.setRange(0, 999999999)
        self.min_spin.setDecimals(2)
        self.min_spin.setValue(float(self.product.get("min_stock", 5) or 0))
        form.addRow("Tồn tối thiểu", self.min_spin)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        apply_dialog_readability(self)

    def value(self):
        return self.min_spin.value()


class BarcodeManagerDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        self.product = product or {}
        self.setWindowTitle("Quản lý mã vạch sản phẩm")
        self.resize(760, 480)
        layout = QVBoxLayout(self)
        title = QLabel(f"Mã vạch phụ · {self.product.get('name','')}")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)
        hint = QLabel(
            "Mỗi mã có thể đại diện cho gói, thùng, kiện hoặc đơn vị quy đổi khác. "
            "Khi quét tại POS, phần mềm sẽ tìm đúng sản phẩm."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QHBoxLayout()
        self.code = QLineEdit()
        self.code.setPlaceholderText("Mã vạch mới")
        self.label = QLineEdit()
        self.label.setPlaceholderText("Nhãn: thùng, kiện...")
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("Đơn vị")
        self.ratio = QDoubleSpinBox()
        self.ratio.setRange(0.000001, 999999999)
        self.ratio.setValue(1)
        self.ratio.setPrefix("× ")
        add_btn = QPushButton("Thêm mã")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_code)
        for widget in (self.code, self.label, self.unit, self.ratio, add_btn):
            form.addWidget(widget)
        layout.addLayout(form)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Mã vạch", "Nhãn", "Đơn vị", "Tỷ lệ", "Xóa"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.reload()

    def reload(self):
        rows = product_barcodes(self.product["id"])
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate([
                row.get("barcode", ""),
                row.get("label", ""),
                row.get("unit_name", ""),
                qty(row.get("unit_ratio", 1)),
            ]):
                self.table.setItem(r, c, QTableWidgetItem(str(value)))
            btn = QPushButton("Xóa")
            btn.setObjectName("danger")
            btn.clicked.connect(
                lambda checked=False, barcode_id=row["id"]: self.remove_code(barcode_id)
            )
            self.table.setCellWidget(r, 4, btn)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 5):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)

    def add_code(self):
        try:
            add_product_barcode(
                self.product["id"],
                self.code.text(),
                self.label.text(),
                self.unit.text(),
                self.ratio.value(),
            )
            self.code.clear()
            self.label.clear()
            self.unit.clear()
            self.ratio.setValue(1)
            self.reload()
        except Exception as exc:
            QMessageBox.critical(self, "Không thêm được mã vạch", str(exc))

    def remove_code(self, barcode_id):
        if QMessageBox.question(
            self, "Xác nhận", "Xóa mã vạch phụ này?"
        ) == QMessageBox.Yes:
            delete_product_barcode(barcode_id)
            self.reload()


class ForecastDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dự báo và đề nghị nhập hàng")
        self.resize(1050, 650)
        layout = QVBoxLayout(self)
        title = QLabel("Dự báo nhu cầu nhập hàng")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)

        tools = QHBoxLayout()
        tools.addWidget(QLabel("Phân tích doanh số"))
        self.days = QComboBox()
        self.days.addItem("14 ngày", 14)
        self.days.addItem("30 ngày", 30)
        self.days.addItem("60 ngày", 60)
        self.days.setCurrentIndex(1)
        self.days.currentIndexChanged.connect(self.reload)
        tools.addWidget(self.days)
        tools.addStretch()
        layout.addLayout(tools)

        self.table = QTableWidget()
        self.table.setHorizontalHeaderLabels([
            "Sản phẩm", "SKU", "Tồn", "Bán TB/ngày",
            "Số ngày còn lại", "Đề nghị nhập", "Trạng thái",
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.reload()

    def reload(self):
        rows = inventory_forecast_rows(self.days.currentData() or 30)
        self.table.setColumnCount(7)
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            days_left = row.get("days_left")
            values = [
                row.get("name", ""),
                row.get("sku", ""),
                qty(row.get("stock", 0)),
                qty(row.get("avg_daily_sales", 0)),
                "Không xác định" if days_left is None else f"{days_left:.1f} ngày",
                qty(row.get("recommended_order", 0)),
                row.get("forecast_status", ""),
            ]
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if c in (2, 3, 4, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, item)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 7):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)


class MovementHistoryDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        self.product = product
        self.rows = []
        self.setWindowTitle("Nhật ký biến động kho")
        self.resize(1100, 680)
        apply_dialog_readability(self)
        layout = QVBoxLayout(self)
        title = QLabel(
            "Nhật ký kho" + (f" · {product.get('name','')}" if product else "")
        )
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)

        filters = QHBoxLayout()
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("Tìm sản phẩm, chứng từ hoặc lý do...")
        filters.addWidget(self.keyword, 1)
        self.movement_type = QComboBox()
        self.movement_type.addItem("Tất cả loại", "")
        for value in (
            "sale", "purchase", "return", "manual_set",
            "manual_adjust", "stocktake",
        ):
            self.movement_type.addItem(value, value)
        filters.addWidget(self.movement_type)
        self.from_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("dd/MM/yyyy")
        self.to_date = QDateEdit(QDate.currentDate())
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("dd/MM/yyyy")
        filters.addWidget(self.from_date)
        filters.addWidget(self.to_date)
        load_btn = QPushButton("Lọc")
        load_btn.setObjectName("primary")
        load_btn.clicked.connect(self.reload)
        filters.addWidget(load_btn)
        export_btn = QPushButton("Xuất Excel")
        export_btn.setObjectName("success")
        export_btn.clicked.connect(self.export_excel)
        filters.addWidget(export_btn)
        layout.addLayout(filters)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Thời gian", "Sản phẩm", "Loại", "Chứng từ",
            "Trước", "Thay đổi", "Sau", "Người thao tác", "Lý do",
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)

        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.reload()

    def reload(self):
        self.rows = list_inventory_movements_filtered(
            self.product.get("id") if self.product else None,
            self.movement_type.currentData() or "",
            "",
            self.from_date.date().toString("yyyy-MM-dd"),
            self.to_date.date().toString("yyyy-MM-dd"),
            self.keyword.text().strip(),
        )
        self.table.setRowCount(len(self.rows))
        for r, item in enumerate(self.rows):
            values = [
                item.get("created_at", ""), item.get("product_name", ""),
                item.get("movement_type", ""), item.get("reference_number", ""),
                qty(item.get("quantity_before")),
                qty(item.get("quantity_change")),
                qty(item.get("quantity_after")),
                item.get("created_by", ""), item.get("reason", ""),
            ]
            for c, value in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(str(value)))
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(8, QHeaderView.Stretch)
        for col in (0, 2, 3, 4, 5, 6, 7):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)

    def export_excel(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất nhật ký kho",
            f"nhat_ky_kho_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            "Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_inventory_movements_excel(self.rows, path)
            QMessageBox.information(self, "Thành công", f"Đã xuất file:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được", str(exc))


class StocktakeDialog(QDialog):
    def __init__(self, parent=None, products=None):
        super().__init__(parent)
        self.products = products or []
        self.setWindowTitle("Kiểm kê kho")
        self.resize(1000, 650)
        apply_dialog_readability(self)
        layout=QVBoxLayout(self)
        title=QLabel("Kiểm kê tồn kho thực tế")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)
        desc=QLabel("Nhập số lượng thực tế. Chỉ các dòng có chênh lệch mới làm thay đổi tồn kho và mọi thay đổi đều được lưu lịch sử.")
        desc.setWordWrap(True); layout.addWidget(desc)
        self.table=QTableWidget(len(self.products),6)
        self.table.setHorizontalHeaderLabels(["Sản phẩm","SKU","ĐVT","Tồn hệ thống","Tồn thực tế","Chênh lệch"] )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for r,p in enumerate(self.products):
            vals=[p.get("name",""),p.get("sku",""),p.get("unit",""),qty(p.get("stock")),qty(p.get("stock")),"0"]
            for c,v in enumerate(vals):
                it=QTableWidgetItem(str(v))
                if c != 4: it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if c in (3,4,5): it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r,c,it)
        self.table.itemChanged.connect(self._recalc)
        h=self.table.horizontalHeader(); h.setSectionResizeMode(0,QHeaderView.Stretch)
        for c in range(1,6): h.setSectionResizeMode(c,QHeaderView.ResizeToContents)
        layout.addWidget(self.table,1)
        self.note=QLineEdit(); self.note.setPlaceholderText("Ghi chú chung cho phiên kiểm kê..."); layout.addWidget(self.note)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Hoàn tất kiểm kê")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def _recalc(self,item):
        if item.column()!=4: return
        try: actual=float(item.text().replace(",","."))
        except Exception: actual=0
        system=float(self.products[item.row()].get("stock",0) or 0)
        self.table.blockSignals(True); self.table.item(item.row(),5).setText(qty(actual-system)); self.table.blockSignals(False)
    def result_data(self):
        items=[]
        for r,p in enumerate(self.products):
            text=self.table.item(r,4).text().strip().replace(",",".")
            try: actual=float(text)
            except Exception: actual=float(p.get("stock",0) or 0)
            items.append({"product_id":p["id"],"product_name":p.get("name",""),"system_qty":float(p.get("stock",0) or 0),"actual_qty":actual})
        return items,self.note.text().strip()


class InventoryPage(QWidget):
    COLUMNS = [
        ("name", "Tên sản phẩm"),
        ("sku", "SKU"),
        ("barcode", "Mã vạch"),
        ("category", "Danh mục"),
        ("stock", "Tồn kho"),
        ("min_stock", "Tối thiểu"),
        ("unit", "ĐVT"),
        ("cost_price", "Giá nhập"),
        ("inventory_value", "Giá trị tồn"),
        ("status_text", "Trạng thái"),
    ]

    def __init__(self):
        super().__init__()
        self.products = []
        self.setObjectName("inventoryPage")
        self.setStyleSheet("""
            QWidget#productsPage, QWidget#inventoryPage { background:#F4F7FB; color:#0F172A; }
            QLabel#title { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#subtitle { color:#64748B; font-size:13px; }
            QLineEdit {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #CBD5E1; border-radius:11px;
                padding:10px 12px; min-height:34px; font-size:14px;
            }
            QLineEdit:focus { border:1px solid #2563EB; }
            QCheckBox { color:#0F172A; font-weight:700; spacing:8px; }
            QPushButton { border-radius:10px; padding:9px 14px; font-weight:900; min-height:36px; }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; }
            QPushButton#primary:hover { background:#1D4ED8; }
            QPushButton#success { background:#10B981; color:#FFFFFF; }
            QPushButton#warning { background:#F59E0B; color:#FFFFFF; }
            QPushButton#danger { background:#FEE2E2; color:#B91C1C; border:1px solid #FECACA; }
            QPushButton#secondary { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
            QPushButton#secondary:hover { background:#F8FAFC; border-color:#94A3B8; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #E2E8F0; border-radius:14px;
                gridline-color:#EEF2F7;
                selection-background-color:#DBEAFE;
                selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#F8FAFC; color:#475569;
                padding:10px; border:none; border-bottom:1px solid #E2E8F0;
                font-weight:900;
            }
            QTableWidget::item { padding:6px; }
        """)
        self._build()
        self.load_inventory()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.addStretch()
        stocktake_btn = QPushButton("Kiểm kê kho")
        stocktake_btn.setObjectName("primary")
        stocktake_btn.clicked.connect(self.open_stocktake)
        header.addWidget(stocktake_btn)

        history_btn = QPushButton("Lịch sử kho")
        history_btn.setObjectName("secondary")
        history_btn.clicked.connect(self.open_movement_history)
        header.addWidget(history_btn)

        barcode_btn = QPushButton("Mã vạch phụ")
        barcode_btn.setObjectName("secondary")
        barcode_btn.clicked.connect(self.open_barcode_manager)
        header.addWidget(barcode_btn)

        forecast_btn = QPushButton("Dự báo nhập hàng")
        forecast_btn.setObjectName("warning")
        forecast_btn.clicked.connect(self.open_forecast)
        header.addWidget(forecast_btn)

        export_btn = QPushButton("Xuất Excel")
        export_btn.setObjectName("success")
        export_btn.clicked.connect(self.export_excel)
        header.addWidget(export_btn)
        layout.addLayout(header)

        tools = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm theo tên, SKU, mã vạch...")
        self.search_input.returnPressed.connect(self.load_inventory)
        tools.addWidget(self.search_input, stretch=1)

        self.low_only = QCheckBox("Chỉ hàng sắp hết")
        self.low_only.stateChanged.connect(self.load_inventory)
        tools.addWidget(self.low_only)

        search_btn = QPushButton("Tìm")
        search_btn.setObjectName("secondary")
        search_btn.clicked.connect(self.load_inventory)
        tools.addWidget(search_btn)

        refresh_btn = QPushButton("Làm mới")
        refresh_btn.setObjectName("secondary")
        refresh_btn.clicked.connect(self.refresh_all)
        tools.addWidget(refresh_btn)
        layout.addLayout(tools)

        stat = QHBoxLayout()
        self.total_label = QLabel("Tổng: 0 sản phẩm")
        self.stock_label = QLabel("Tổng tồn: 0")
        self.low_label = QLabel("Sắp hết: 0")
        self.value_label = QLabel("Giá trị tồn: 0 đ")
        for lbl in [self.total_label, self.stock_label, self.low_label, self.value_label]:
            box = QFrame()
            box.setStyleSheet("background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:12px;")
            box_lay = QHBoxLayout(box)
            box_lay.setContentsMargins(14, 10, 14, 10)
            lbl.setStyleSheet("color:#0F172A;font-size:14px;font-weight:900;background:transparent;")
            box_lay.addWidget(lbl)
            stat.addWidget(box)
        layout.addLayout(stat)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels([label for _, label in self.COLUMNS])
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, len(self.COLUMNS)):
            header.setSectionResizeMode(col, QHeaderView.Fixed)
        for col in range(1, len(self.COLUMNS)):
            self.table.setColumnWidth(col, 120 if col < len(self.COLUMNS)-1 else 110)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.verticalHeader().setMinimumSectionSize(54)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.adjust_selected)
        layout.addWidget(self.table, stretch=1)

        actions = QHBoxLayout()
        actions.addStretch()
        adjust_btn = QPushButton("Điều chỉnh tồn")
        adjust_btn.setObjectName("primary")
        adjust_btn.clicked.connect(self.adjust_selected)
        actions.addWidget(adjust_btn)

        min_btn = QPushButton("Tồn tối thiểu")
        min_btn.setObjectName("warning")
        min_btn.clicked.connect(self.set_min_selected)
        actions.addWidget(min_btn)
        layout.addLayout(actions)

    def selected_product(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.products):
            QMessageBox.warning(self, "Chưa chọn", "Vui lòng chọn một sản phẩm.")
            return None
        return self.products[row]

    def load_inventory(self):
        keyword = self.search_input.text().strip()
        low_only = self.low_only.isChecked()
        self.products = list_inventory(keyword=keyword, low_only=low_only)
        self.render_table()
        self.render_summary()

    def refresh_all(self):
        self.search_input.clear()
        self.low_only.setChecked(False)
        self.load_inventory()

    def render_summary(self):
        keyword = self.search_input.text().strip()
        summary = inventory_summary(keyword=keyword)
        self.total_label.setText(f"Tổng: {summary['total_products']} sản phẩm")
        self.stock_label.setText(f"Tổng tồn: {qty(summary['total_stock'])}")
        self.low_label.setText(
            f"Sắp hết: {summary['low_count']} • Hết: {summary['out_count']} "
            f"• Âm: {summary['negative_count']}"
        )
        self.value_label.setText(f"Giá trị tồn: {money(summary['total_value'])}")

    def render_table(self):
        self.table.setRowCount(len(self.products))
        for row, product in enumerate(self.products):
            for col, (key, _) in enumerate(self.COLUMNS):
                value = product.get(key, "")
                if key in {"cost_price", "inventory_value"}:
                    text = money(value)
                elif key in {"stock", "min_stock"}:
                    text = qty(value)
                else:
                    text = str(value or "")
                item = QTableWidgetItem(text)
                # MODULE47_INVENTORY_STATUS_COLOR
                if key == "status_text" and text == "Âm kho":
                    item.setForeground(QColor("#991B1B"))
                    item.setBackground(QColor("#FEE2E2"))
                elif key == "status_text" and text == "Hết hàng":
                    item.setForeground(QColor("#B91C1C"))
                    item.setBackground(QColor("#FFF1F2"))
                elif key == "status_text" and text == "Sắp hết":
                    item.setForeground(QColor("#B45309"))
                    item.setBackground(QColor("#FFFBEB"))
                elif key == "status_text":
                    item.setForeground(QColor("#047857"))
                    item.setBackground(QColor("#ECFDF5"))
                if key in {"stock", "min_stock", "cost_price", "inventory_value"}:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, col, item)

    def adjust_selected(self):
        product = self.selected_product()
        if not product:
            return
        dialog = AdjustStockDialog(self, product)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.result_data()
            try:
                if data["set_direct"]:
                    set_product_stock(product["id"], data["new_stock"], data["reason"] or "Điều chỉnh trực tiếp")
                else:
                    adjust_product_stock(product, data["change_qty"], data["reason"])
                QMessageBox.information(self, "Thành công", "Đã cập nhật tồn kho.")
                self.load_inventory()
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def set_min_selected(self):
        product = self.selected_product()
        if not product:
            return
        dialog = MinStockDialog(self, product)
        if dialog.exec() == QDialog.Accepted:
            try:
                set_min_stock(product, dialog.value())
                QMessageBox.information(self, "Thành công", "Đã cập nhật tồn tối thiểu.")
                self.load_inventory()
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", str(e))

    def open_movement_history(self):
        product = None
        row = self.table.currentRow()
        if 0 <= row < len(self.products):
            product = self.products[row]
        MovementHistoryDialog(self, product).exec()

    def open_stocktake(self):
        products = list_inventory(keyword=self.search_input.text().strip(), low_only=False, limit=10000)
        if not products:
            QMessageBox.information(self, "Kiểm kê kho", "Không có sản phẩm để kiểm kê.")
            return
        dialog = StocktakeDialog(self, products)
        if dialog.exec() != QDialog.Accepted:
            return
        items, note = dialog.result_data()
        changed = sum(1 for i in items if abs(float(i["actual_qty"]) - float(i["system_qty"])) > 1e-9)
        if changed == 0:
            QMessageBox.information(self, "Kiểm kê kho", "Không có chênh lệch tồn kho.")
            return
        answer = QMessageBox.question(self, "Xác nhận kiểm kê", f"Có {changed} sản phẩm chênh lệch. Bạn có chắc muốn cập nhật tồn kho thực tế?")
        if answer != QMessageBox.Yes:
            return
        try:
            result = apply_stocktake(items, note=note)
            QMessageBox.information(self, "Hoàn tất", f"Đã tạo phiếu {result['stocktake_number']} và cập nhật {result['changed_items']} sản phẩm.")
            self.load_inventory()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi kiểm kê", str(e))

    def open_barcode_manager(self):
        product = self.selected_product()
        if product:
            BarcodeManagerDialog(self, product).exec()

    def open_forecast(self):
        ForecastDialog(self).exec()

    def export_excel(self):
        filename = f"Ton_kho_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Lưu báo cáo tồn kho", filename, "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            export_inventory_excel(path, self.search_input.text().strip(), self.low_only.isChecked())
            try:
                os.startfile(path)
            except Exception:
                pass
            QMessageBox.information(self, "Thành công", f"Đã xuất file:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))
