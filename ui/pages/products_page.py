from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox, QDoubleSpinBox, QSpinBox, QComboBox,
    QFrame, QScrollArea, QGridLayout, QFileDialog
)

from services.product_service import (
    list_products, product_count, product_summary,
    create_product, save_product, remove_product
)
from ui.ui_polish import apply_dialog_readability
from services.product_excel_service import export_products, import_products, create_import_template


CURRENCY_COLUMNS = {"cost_price", "selling_price", "unit2_price", "unit3_price"}


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


class ProductDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.product = product or {}
        self.setWindowTitle("Sản phẩm")
        self.resize(560, 640)
        self.setMinimumSize(520, 520)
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
        self.inputs = {}
        self._build()
        self._load()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        title = QLabel("THÔNG TIN SẢN PHẨM")
        title.setStyleSheet("font-size: 20px; font-weight: 800; margin-bottom: 4px;")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        layout.addWidget(scroll, stretch=1)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        scroll.setWidget(content)

        form = QFormLayout(content)
        form.setContentsMargins(0, 0, 8, 0)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.inputs["name"] = QLineEdit()
        self.inputs["sku"] = QLineEdit()
        self.inputs["barcode"] = QLineEdit()
        self.inputs["category"] = QLineEdit()
        self.inputs["unit"] = QLineEdit()

        self.inputs["cost_price"] = self._money_spin()
        self.inputs["selling_price"] = self._money_spin()
        self.inputs["stock"] = self._qty_spin()
        self.inputs["min_stock"] = self._qty_spin()

        self.inputs["unit2_name"] = QLineEdit()
        self.inputs["unit2_qty"] = self._qty_spin()
        self.inputs["unit2_price"] = self._money_spin()

        self.inputs["unit3_name"] = QLineEdit()
        self.inputs["unit3_qty"] = self._qty_spin()
        self.inputs["unit3_price"] = self._money_spin()

        self.inputs["image_url"] = QLineEdit()
        self.inputs["is_active"] = QComboBox()
        self.inputs["is_active"].addItems(["Đang bán", "Ngừng bán"])

        labels = [
            ("Tên sản phẩm *", "name"),
            ("SKU", "sku"),
            ("Mã vạch", "barcode"),
            ("Danh mục", "category"),
            ("Đơn vị chính", "unit"),
            ("Giá nhập", "cost_price"),
            ("Giá bán", "selling_price"),
            ("Tồn kho", "stock"),
            ("Tồn tối thiểu", "min_stock"),
            ("Đơn vị 2", "unit2_name"),
            ("Quy đổi ĐV2", "unit2_qty"),
            ("Giá bán ĐV2", "unit2_price"),
            ("Đơn vị 3", "unit3_name"),
            ("Quy đổi ĐV3", "unit3_qty"),
            ("Giá bán ĐV3", "unit3_price"),
            ("Ảnh / đường dẫn", "image_url"),
            ("Trạng thái", "is_active"),
        ]
        for label, key in labels:
            form.addRow(label, self.inputs[key])

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.setStyleSheet("""
            QDialogButtonBox { background: #F8FAFC; }
            QPushButton { min-width: 110px; min-height: 34px; }
        """)
        apply_dialog_readability(self)
        buttons.button(QDialogButtonBox.Save).setText("Lưu")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons, stretch=0)

    def _money_spin(self):
        spin = QDoubleSpinBox()
        spin.setMaximum(999999999)
        spin.setDecimals(0)
        spin.setSingleStep(1000)
        return spin

    def _qty_spin(self):
        spin = QDoubleSpinBox()
        spin.setMaximum(999999999)
        spin.setDecimals(2)
        spin.setSingleStep(1)
        return spin

    def _load(self):
        for key, widget in self.inputs.items():
            value = self.product.get(key, "")
            if isinstance(widget, QLineEdit):
                widget.setText(str(value or ""))
            elif isinstance(widget, QDoubleSpinBox):
                try:
                    widget.setValue(float(value or 0))
                except Exception:
                    widget.setValue(0)
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(0 if int(value or 1) == 1 else 1)

        if not self.inputs["category"].text():
            self.inputs["category"].setText("Khác")
        if not self.inputs["unit"].text():
            self.inputs["unit"].setText("cái")
        if self.inputs["min_stock"].value() == 0:
            self.inputs["min_stock"].setValue(5)

    def data(self):
        result = {}
        for key, widget in self.inputs.items():
            if isinstance(widget, QLineEdit):
                result[key] = widget.text().strip()
            elif isinstance(widget, QDoubleSpinBox):
                result[key] = widget.value()
            elif isinstance(widget, QComboBox):
                result[key] = 1 if widget.currentIndex() == 0 else 0
        return result

    def accept(self):
        if not self.inputs["name"].text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Bạn phải nhập tên sản phẩm.")
            return
        super().accept()


class ProductsPage(QWidget):
    COLUMNS = [
        ("name", "Tên sản phẩm"),
        ("sku", "SKU"),
        ("barcode", "Mã vạch"),
        ("category", "Danh mục"),
        ("cost_price", "Giá nhập"),
        ("selling_price", "Giá bán"),
        ("stock", "Tồn"),
        ("unit", "ĐVT"),
        ("min_stock", "Tối thiểu"),
        ("is_active", "Trạng thái"),
    ]

    def __init__(self):
        super().__init__()
        self.products = []
        self.current_page = 1
        self.page_size = 100
        self.total_items = 0
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(350)
        self._search_timer.timeout.connect(self._reset_and_load)
        self.setObjectName("productsPage")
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
        self.load_products()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.addStretch()

        template_btn = QPushButton("File mẫu")
        template_btn.setObjectName("secondary")
        template_btn.setToolTip("Tải file Excel mẫu để nhập sản phẩm")
        template_btn.clicked.connect(self.download_template)
        header.addWidget(template_btn)

        import_btn = QPushButton("Nhập Excel")
        import_btn.setObjectName("success")
        import_btn.setToolTip("Nhập danh sách từ Excel/CSV, hỗ trợ cột xuất từ KiotViet và phần mềm khác")
        import_btn.clicked.connect(self.import_excel)
        header.addWidget(import_btn)

        export_btn = QPushButton("Xuất Excel")
        export_btn.setObjectName("secondary")
        export_btn.clicked.connect(self.export_excel)
        header.addWidget(export_btn)

        add_btn = QPushButton("Thêm sản phẩm")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_product_dialog)
        header.addWidget(add_btn)
        layout.addLayout(header)

        tools = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm theo tên, SKU hoặc mã vạch...")
        self.search_input.returnPressed.connect(self._reset_and_load)
        self.search_input.textChanged.connect(lambda: self._search_timer.start())
        tools.addWidget(self.search_input, stretch=1)

        search_btn = QPushButton("Tìm")
        search_btn.setObjectName("secondary")
        search_btn.clicked.connect(self._reset_and_load)
        tools.addWidget(search_btn)

        refresh_btn = QPushButton("Làm mới")
        refresh_btn.setObjectName("secondary")
        refresh_btn.clicked.connect(self.refresh_all)
        tools.addWidget(refresh_btn)
        layout.addLayout(tools)

        stat = QHBoxLayout()
        self.total_label = QLabel("Tổng: 0 sản phẩm")
        self.low_label = QLabel("Sắp hết: 0")
        self.value_label = QLabel("Giá trị tồn: 0 đ")
        for lbl in [self.total_label, self.low_label, self.value_label]:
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
        widths = [0, 110, 120, 120, 90, 90, 105, 110]
        for col in range(1, min(len(self.COLUMNS), len(widths))):
            self.table.setColumnWidth(col, widths[col])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.verticalHeader().setMinimumSectionSize(54)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.edit_selected)
        layout.addWidget(self.table, stretch=1)

        pager = QHBoxLayout()
        self.page_info = QLabel("Trang 1/1")
        self.page_info.setStyleSheet("color:#475569;font-weight:800;")
        self.prev_btn = QPushButton("Trang trước")
        self.prev_btn.setObjectName("secondary")
        self.prev_btn.clicked.connect(self.previous_page)
        self.next_btn = QPushButton("Trang sau")
        self.next_btn.setObjectName("secondary")
        self.next_btn.clicked.connect(self.next_page)
        self.page_size_combo = QComboBox()
        self.page_size_combo.addItems(["50", "100", "200", "500"])
        self.page_size_combo.setCurrentText("100")
        self.page_size_combo.setToolTip("Số sản phẩm hiển thị trên mỗi trang")
        self.page_size_combo.currentTextChanged.connect(self.change_page_size)
        pager.addWidget(self.page_info)
        pager.addStretch()
        pager.addWidget(QLabel("Mỗi trang:"))
        pager.addWidget(self.page_size_combo)
        pager.addWidget(self.prev_btn)
        pager.addWidget(self.next_btn)
        layout.addLayout(pager)

        actions = QHBoxLayout()
        actions.addStretch()
        edit_btn = QPushButton("Sửa")
        edit_btn.setObjectName("secondary")
        edit_btn.setFixedSize(82, 42)
        edit_btn.clicked.connect(self.edit_selected)
        actions.addWidget(edit_btn)

        delete_btn = QPushButton("Xóa")
        delete_btn.setObjectName("danger")
        delete_btn.setFixedSize(82, 42)
        delete_btn.clicked.connect(self.delete_selected)
        actions.addWidget(delete_btn)
        layout.addLayout(actions)


    def download_template(self):
        path, _ = QFileDialog.getSaveFileName(self, "Lưu file mẫu nhập sản phẩm", "Mau_nhap_san_pham.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        try:
            create_import_template(path)
            QMessageBox.information(self, "Hoàn tất", "Đã tạo file mẫu nhập sản phẩm.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi", str(exc))

    def export_excel(self):
        path, _ = QFileDialog.getSaveFileName(self, "Xuất danh sách sản phẩm", "Danh_sach_san_pham.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        try:
            count = export_products(path, list_products("", limit=100000))
            QMessageBox.information(self, "Hoàn tất", f"Đã xuất {count} sản phẩm ra Excel.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi xuất Excel", str(exc))

    def import_excel(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file sản phẩm", "", "Dữ liệu sản phẩm (*.xlsx *.xlsm *.csv)")
        if not path:
            return
        answer = QMessageBox.question(
            self, "Xử lý sản phẩm trùng",
            "Khi trùng SKU, mã vạch hoặc tên sản phẩm, bạn có muốn cập nhật dữ liệu từ file không?\n\n"
            "Chọn Yes: cập nhật sản phẩm trùng.\nChọn No: bỏ qua sản phẩm trùng.",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes
        )
        if answer == QMessageBox.Cancel:
            return
        try:
            result = import_products(path, update_duplicates=(answer == QMessageBox.Yes))
            self.load_products()
            detail = (f"Thêm mới: {result['created']}\nCập nhật: {result['updated']}\n"
                      f"Bỏ qua: {result['skipped']}\nLỗi: {len(result['errors'])}")
            if result["errors"]:
                detail += "\n\nMột số lỗi đầu tiên:\n" + "\n".join(result["errors"][:8])
            QMessageBox.information(self, "Kết quả nhập sản phẩm", detail)
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi nhập dữ liệu", str(exc))

    def refresh_all(self):
        self.search_input.clear()
        self.current_page = 1
        self.load_products()

    def _reset_and_load(self):
        self.current_page = 1
        self.load_products()

    def change_page_size(self, value):
        try:
            self.page_size = max(10, int(value))
        except Exception:
            self.page_size = 100
        self.current_page = 1
        self.load_products()

    def previous_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self.load_products()

    def next_page(self):
        total_pages = max(1, (self.total_items + self.page_size - 1) // self.page_size)
        if self.current_page < total_pages:
            self.current_page += 1
            self.load_products()

    def load_products(self):
        keyword = self.search_input.text().strip()
        self.total_items = product_count(keyword)
        total_pages = max(1, (self.total_items + self.page_size - 1) // self.page_size)
        self.current_page = min(max(1, self.current_page), total_pages)
        offset = (self.current_page - 1) * self.page_size
        self.products = list_products(keyword, limit=self.page_size, offset=offset)
        self.render_table()
        self.update_summary()
        self.page_info.setText(
            f"Trang {self.current_page}/{total_pages} • {self.total_items:,} sản phẩm"
        )
        self.prev_btn.setEnabled(self.current_page > 1)
        self.next_btn.setEnabled(self.current_page < total_pages)

    def render_table(self):
        self.table.setRowCount(0)
        for row, product in enumerate(self.products):
            self.table.insertRow(row)
            for col, (key, _) in enumerate(self.COLUMNS):
                value = product.get(key, "")
                if key in CURRENCY_COLUMNS:
                    text = money(value)
                elif key == "is_active":
                    text = "Đang bán" if int(value or 0) == 1 else "Ngừng bán"
                else:
                    text = str(value if value is not None else "")
                item = QTableWidgetItem(text)
                if key in ["cost_price", "selling_price", "stock", "min_stock"]:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                # MODULE47_STATUS_COLOR
                if key == "is_active":
                    if "Đang bán" in text:
                        item.setForeground(QColor("#047857"))
                        item.setBackground(QColor("#ECFDF5"))
                    else:
                        item.setForeground(QColor("#B91C1C"))
                        item.setBackground(QColor("#FEF2F2"))
                if key == "stock":
                    try:
                        if float(product.get("stock", 0) or 0) <= float(product.get("min_stock", 0) or 0):
                            item.setForeground(QColor("#B45309"))
                            item.setBackground(QColor("#FFFBEB"))
                    except Exception:
                        pass
                self.table.setItem(row, col, item)

    def update_summary(self):
        summary = product_summary(self.search_input.text().strip())
        self.total_label.setText(f"Tổng: {summary['total']:,} sản phẩm")
        self.low_label.setText(f"Sắp hết: {summary['low_stock']:,}")
        self.value_label.setText(f"Giá trị tồn: {money(summary['inventory_value'])}")

    def selected_product(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.products):
            return None
        return self.products[row]

    def add_product_dialog(self):
        dialog = ProductDialog(self)
        if dialog.exec() == QDialog.Accepted:
            try:
                create_product(dialog.data())
                self.load_products()
                QMessageBox.information(self, "Thành công", "Đã thêm sản phẩm.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi", str(exc))

    def edit_selected(self):
        product = self.selected_product()
        if not product:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn sản phẩm cần sửa.")
            return
        dialog = ProductDialog(self, product)
        if dialog.exec() == QDialog.Accepted:
            try:
                save_product(product["id"], dialog.data())
                self.load_products()
                QMessageBox.information(self, "Thành công", "Đã cập nhật sản phẩm.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi", str(exc))

    def delete_selected(self):
        product = self.selected_product()
        if not product:
            QMessageBox.warning(self, "Thông báo", "Vui lòng chọn sản phẩm cần xóa.")
            return
        ok = QMessageBox.question(
            self,
            "Xác nhận",
            f"Xóa sản phẩm: {product.get('name','')}?",
        )
        if ok == QMessageBox.Yes:
            try:
                remove_product(product["id"])
                self.load_products()
                QMessageBox.information(self, "Thành công", "Đã xóa sản phẩm.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi", str(exc))
