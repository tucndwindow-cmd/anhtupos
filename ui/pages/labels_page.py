from __future__ import annotations

import os
import tempfile
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QFileDialog,
    QMessageBox, QAbstractItemView
)

from database import get_products
from services.label_service import (
    ensure_product_barcode, assign_missing_barcodes, build_label_pdf, print_pdf_windows
)


class LabelsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.products = []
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
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(13)

        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm tên, SKU hoặc mã vạch...")
        self.search.returnPressed.connect(self.refresh)
        tools.addWidget(self.search, 1)

        find_btn = QPushButton("Tìm / Làm mới")
        find_btn.setObjectName("secondary")
        find_btn.clicked.connect(self.refresh)
        tools.addWidget(find_btn)

        auto_btn = QPushButton("Tạo mã cho SP chưa có")
        auto_btn.setObjectName("secondary")
        auto_btn.clicked.connect(self.auto_barcodes)
        tools.addWidget(auto_btn)
        lay.addLayout(tools)

        config = QHBoxLayout()
        config.addWidget(QLabel("Loại tem:"))
        self.mode = QComboBox()
        self.mode.addItem("Mã vạch Code 128", "barcode")
        self.mode.addItem("Mã QR", "qr")
        config.addWidget(self.mode)

        config.addWidget(QLabel("Số cột A4:"))
        self.columns = QSpinBox()
        self.columns.setRange(2, 4)
        self.columns.setValue(3)
        config.addWidget(self.columns)
        config.addStretch()

        export_btn = QPushButton("Xuất PDF tem")
        export_btn.setObjectName("primary")
        export_btn.clicked.connect(self.export_pdf)
        config.addWidget(export_btn)

        print_btn = QPushButton("In tem")
        print_btn.setObjectName("success")
        print_btn.clicked.connect(self.print_labels)
        config.addWidget(print_btn)
        lay.addLayout(config)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tên sản phẩm", "SKU", "Mã vạch", "Giá bán", "Tồn kho", "Số tem"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 170)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(4, 100)
        self.table.setColumnWidth(5, 150)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(58)
        self.table.verticalHeader().setMinimumSectionSize(58)
        self.table.setAlternatingRowColors(True)
        lay.addWidget(self.table, 1)

        hint = QLabel("Mẹo: nhập Số tem = 0 để bỏ qua sản phẩm. Mã còn trống sẽ được tạo tự động trước khi xuất.")
        hint.setStyleSheet("color:#64748B; font-style:italic;")
        lay.addWidget(hint)

    def refresh(self):
        kw = self.search.text().strip()
        self.products = get_products(kw, limit=999999)
        self.table.setRowCount(0)
        for row, p in enumerate(self.products):
            self.table.insertRow(row)
            values = [
                p.get("name", ""),
                p.get("sku", ""),
                p.get("barcode", ""),
                f'{float(p.get("selling_price", 0) or 0):,.0f} đ',
                f'{float(p.get("stock", 0) or 0):g}',
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(row, col, item)
            qty = QSpinBox()
            qty.setRange(0, 9999)
            qty.setValue(0)
            qty.setAlignment(Qt.AlignCenter)
            qty.setMinimumWidth(110)
            qty.setMaximumWidth(132)
            qty.setFixedHeight(40)
            self.table.setCellWidget(row, 5, qty)

    def auto_barcodes(self):
        try:
            count = assign_missing_barcodes()
            self.refresh()
            QMessageBox.information(self, "Hoàn tất", f"Đã tạo mã vạch cho {count} sản phẩm chưa có mã.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi", str(exc))

    def selected_items(self):
        items = []
        for row, p in enumerate(self.products):
            qty_widget = self.table.cellWidget(row, 5)
            qty = qty_widget.value() if qty_widget else 0
            if qty > 0:
                product = dict(p)
                if not str(product.get("barcode") or "").strip():
                    product["barcode"] = ensure_product_barcode(int(product["id"]))
                items.append({"product": product, "quantity": qty})
        return items

    def build_labels(self, path):
        items = self.selected_items()
        if not items:
            raise ValueError("Bạn chưa nhập số lượng tem cho sản phẩm nào.")
        return build_label_pdf(items, path, self.mode.currentData(), self.columns.value())

    def export_pdf(self):
        default = Path.home() / "Desktop" / f"tem_san_pham_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        path, _ = QFileDialog.getSaveFileName(self, "Lưu file tem", str(default), "PDF (*.pdf)")
        if not path:
            return
        try:
            self.build_labels(path)
            try:
                os.startfile(path)
            except Exception:
                pass
            self.refresh()
            QMessageBox.information(self, "Thành công", f"Đã tạo file tem:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi tạo tem", str(exc))

    def print_labels(self):
        path = os.path.join(tempfile.gettempdir(), "antu_pos_labels.pdf")
        try:
            self.build_labels(path)
            print_pdf_windows(path)
            self.refresh()
            QMessageBox.information(self, "Đã gửi lệnh in", "File tem đã được gửi tới trình in mặc định của Windows.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi in tem", str(exc))
