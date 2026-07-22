from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QDateEdit, QFileDialog, QFrame, QComboBox, QDoubleSpinBox, QTextEdit
)
from PySide6.QtCore import QDate
from PySide6.QtGui import QColor

from services.invoice_service import (
    filter_invoices_by_date,
    invoice_items,
    remove_invoices_by_range,
    money,
    export_invoice_items_excel,
    return_summary,
    return_history,
    process_return,
)
from services.print_service import print_invoice

from services.auth_service import has_permission, current_user
from ui.modern_components import fix_action_table
from ui.ui_polish import apply_dialog_readability


class ReturnInvoiceDialog(QDialog):
    def __init__(self, invoice, parent=None):
        super().__init__(parent)
        self.invoice=invoice
        self.setWindowTitle(f"Trả hàng - {invoice.get('invoice_number','')}")
        self.resize(840, 620)
        apply_dialog_readability(self)
        self._build()

    def _build(self):
        layout=QVBoxLayout(self); layout.setContentsMargins(20,20,20,20); layout.setSpacing(12)
        title=QLabel("TRẢ HÀNG / HOÀN TIỀN"); title.setObjectName("title"); layout.addWidget(title)
        hint=QLabel("Chỉ nhập số lượng thực tế khách trả. Phần mềm sẽ tự hoàn tồn kho và lưu lịch sử, không xóa hóa đơn gốc.")
        hint.setWordWrap(True); hint.setStyleSheet("color:#64748B;"); layout.addWidget(hint)
        items=invoice_items(self.invoice["id"]); returned=return_summary(self.invoice["id"])
        self.table=QTableWidget(0,6); self.table.setHorizontalHeaderLabels(["Sản phẩm","Đã bán","Đã trả","Còn trả được","SL trả","Tiền hoàn"]); layout.addWidget(self.table,1)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        for c in range(1,6): self.table.horizontalHeader().setSectionResizeMode(c,QHeaderView.ResizeToContents)
        self.spinboxes=[]
        for item in items:
            sold=float(item.get("quantity",0) or 0); old=float(returned.get(int(item["id"]),0)); remain=max(0.0,sold-old)
            row=self.table.rowCount(); self.table.insertRow(row)
            vals=[item.get("product_name",""),f"{sold:g}",f"{old:g}",f"{remain:g}"]
            for col,val in enumerate(vals):
                cell=QTableWidgetItem(val); cell.setTextAlignment(Qt.AlignCenter if col else Qt.AlignLeft|Qt.AlignVCenter); self.table.setItem(row,col,cell)
            spin=QDoubleSpinBox(); spin.setDecimals(3); spin.setRange(0,remain); spin.setSingleStep(1); spin.setFixedWidth(110)
            money_cell=QTableWidgetItem(money(0)); money_cell.setTextAlignment(Qt.AlignCenter); self.table.setItem(row,5,money_cell)
            spin.valueChanged.connect(lambda v,r=row,price=float(item.get("unit_price",0) or 0): self.table.item(r,5).setText(money(v*price)))
            self.table.setCellWidget(row,4,spin); self.spinboxes.append((item,spin))
        form=QHBoxLayout(); form.addWidget(QLabel("Hoàn tiền qua:")); self.method=QComboBox(); self.method.addItems(["Tiền mặt","Chuyển khoản","Không hoàn tiền"]); form.addWidget(self.method); form.addStretch(); layout.addLayout(form)
        self.note=QTextEdit(); self.note.setPlaceholderText("Lý do trả hàng / ghi chú..."); self.note.setMaximumHeight(80); layout.addWidget(self.note)
        history=return_history(self.invoice["id"]); hist_text="Chưa có lần trả hàng nào." if not history else "Lịch sử: " + " | ".join(f"{r['return_number']}: {money(r['refund_amount'])}" for r in history[:3])
        lbl=QLabel(hist_text); lbl.setWordWrap(True); lbl.setStyleSheet("color:#475569;font-weight:700;"); layout.addWidget(lbl)
        actions=QHBoxLayout(); actions.addStretch(); cancel=QPushButton("Hủy"); cancel.setObjectName("secondary"); cancel.clicked.connect(self.reject); save=QPushButton("Xác nhận trả hàng"); save.setObjectName("danger"); save.clicked.connect(self.submit); actions.addWidget(cancel); actions.addWidget(save); layout.addLayout(actions)

    def submit(self):
        selected=[{"sale_item_id":item["id"],"quantity":spin.value()} for item,spin in self.spinboxes if spin.value()>0]
        if not selected:
            QMessageBox.information(self,"Chưa chọn","Hãy nhập số lượng trả ít nhất một sản phẩm."); return
        if QMessageBox.question(self,"Xác nhận","Xác nhận hoàn tồn kho và ghi nhận trả hàng?",QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes: return
        try:
            number,amount=process_return(self.invoice["id"],selected,self.method.currentText(),self.note.toPlainText(),current_user().username)
            QMessageBox.information(self,"Thành công",f"Đã tạo phiếu {number}.\nSố tiền hoàn: {money(amount)}")
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self,"Không thể trả hàng",str(exc))


class InvoiceDetailDialog(QDialog):
    def __init__(self, invoice, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.invoice = invoice
        self.setWindowTitle(f"Chi tiết hóa đơn {invoice.get('invoice_number', '')}")
        self.resize(820, 620)
        self.setStyleSheet("""
            QDialog { background: #F8FAFC; }
            QLabel#title { font-size: 22px; font-weight: 800; color: #0F172A; }
            QLabel#muted { color: #64748B; }
            QTableWidget { background: white; border:1px solid #E2E8F0; border-radius:12px; }
            QHeaderView::section { background:#EFF6FF; padding:9px; border:none; font-weight:800; }
            QPushButton { border-radius:10px; padding:10px 16px; font-weight:700; background:#2563EB; color:white; }
        """)
        apply_dialog_readability(self)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("CHI TIẾT HÓA ĐƠN")
        title.setObjectName("title")
        layout.addWidget(title)

        info = QLabel(
            f"Mã HĐ: {self.invoice.get('invoice_number','')}   |   "
            f"Thời gian: {self.invoice.get('created_at','')}   |   "
            f"Khách: {self.invoice.get('customer_name','Khách lẻ') or 'Khách lẻ'}   |   "
            f"TT: {self.invoice.get('payment_method','')}"
        )
        info.setObjectName("muted")
        layout.addWidget(info)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Sản phẩm", "SL", "ĐVT", "Đơn giá", "Thành tiền", "Giá vốn"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 6):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        fix_action_table(self.table, None, 188, 56)
        layout.addWidget(self.table, stretch=1)

        total_qty = 0
        total_amount = 0
        for item in invoice_items(self.invoice["id"]):
            row = self.table.rowCount()
            self.table.insertRow(row)
            qty = float(item.get("quantity", 0) or 0)
            subtotal = float(item.get("subtotal", 0) or 0)
            total_qty += qty
            total_amount += subtotal
            values = [
                item.get("product_name", ""),
                f"{qty:g}",
                item.get("sale_unit", "") or "",
                money(item.get("unit_price", 0)),
                money(subtotal),
                money(item.get("cost_price", 0)),
            ]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col in (1, 2, 3, 4, 5):
                    cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, col, cell)

        discount = float(self.invoice.get("discount_amount") or 0)
        paid = float(self.invoice.get("paid_amount") or 0)
        change = float(self.invoice.get("change_amount") or 0)
        summary = QLabel(
            f"Tổng SL: {total_qty:g}     |     Tiền hàng: {money(total_amount)}     |     "
            f"Giảm: {money(discount)}     |     Phải thu: {money(self.invoice.get('total_amount', total_amount))}     |     "
            f"Khách đưa: {money(paid)}     |     Thối: {money(change)}"
        )
        summary.setStyleSheet("font-size:16px; font-weight:800; color:#2563EB;")
        layout.addWidget(summary)

        actions = QHBoxLayout()
        print_btn = QPushButton("In hóa đơn")
        print_btn.clicked.connect(self.print_current_invoice)
        return_btn = QPushButton("Trả hàng")
        return_btn.setObjectName("danger")
        return_btn.setVisible(has_permission("return_invoice"))
        return_btn.clicked.connect(self.open_return_dialog)
        close_btn = QPushButton("Đóng")
        close_btn.clicked.connect(self.accept)
        actions.addWidget(print_btn)
        actions.addWidget(return_btn)
        actions.addWidget(close_btn)
        layout.addLayout(actions)

    def open_return_dialog(self):
        dialog=ReturnInvoiceDialog(self.invoice,self)
        if dialog.exec()==QDialog.Accepted:
            self.accept()

    def print_current_invoice(self):
        try:
            print_invoice(self.invoice, invoice_items(self.invoice["id"]))
            QMessageBox.information(self, "In hóa đơn", "Đã gửi lệnh in hóa đơn.")
        except Exception as e:
            QMessageBox.warning(self, "Lỗi in hóa đơn", str(e))


class InvoicesPage(QWidget):
    COLUMNS = [
        ("invoice_number", "Mã HĐ"),
        ("created_at", "Thời gian"),
        ("customer_name", "Khách hàng"),
        ("total_amount", "Tổng tiền"),
        ("profit", "Lợi nhuận"),
        ("payment_method", "Thanh toán"),
        ("status", "Trạng thái"),
    ]

    def __init__(self):
        super().__init__()
        self.invoices = []
        self.setObjectName("invoicesPage")
        self.setStyleSheet("""
            QWidget#invoicesPage, QWidget#reportsPage { background:#F4F7FB; color:#0F172A; }
            QLabel#title { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#subtitle { color:#64748B; font-size:13px; }
            QLabel#cardValue { font-size:22px; font-weight:900; color:#2563EB; }
            QLabel#cardTitle { color:#64748B; font-weight:800; }
            QFrame#card {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLineEdit, QDateEdit, QComboBox {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #CBD5E1; border-radius:11px;
                padding:9px 11px; min-height:34px; font-size:14px;
            }
            QLineEdit:focus, QDateEdit:focus, QComboBox:focus { border:1px solid #2563EB; }
            QPushButton { border-radius:10px; padding:9px 14px; font-weight:900; min-height:36px; }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; }
            QPushButton#success { background:#10B981; color:#FFFFFF; }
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
        self.load_invoices()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.addStretch()

        export_btn = QPushButton("Xuất Excel chi tiết")
        export_btn.setObjectName("success")
        export_btn.clicked.connect(self.export_excel)
        header.addWidget(export_btn)
        layout.addLayout(header)

        filter_bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm mã hóa đơn hoặc tên sản phẩm...")
        self.search_input.returnPressed.connect(self.load_invoices)
        filter_bar.addWidget(self.search_input, stretch=1)

        self.from_date = QDateEdit()
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("yyyy-MM-dd")
        self.from_date.setDate(QDate.currentDate().addMonths(-1))
        filter_bar.addWidget(QLabel("Từ:"))
        filter_bar.addWidget(self.from_date)

        self.to_date = QDateEdit()
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("yyyy-MM-dd")
        self.to_date.setDate(QDate.currentDate())
        filter_bar.addWidget(QLabel("Đến:"))
        filter_bar.addWidget(self.to_date)

        search_btn = QPushButton("Lọc")
        search_btn.setObjectName("primary")
        search_btn.clicked.connect(self.load_invoices)
        filter_bar.addWidget(search_btn)

        refresh_btn = QPushButton("Tất cả")
        refresh_btn.setObjectName("secondary")
        refresh_btn.clicked.connect(self.load_all)
        filter_bar.addWidget(refresh_btn)

        delete_btn = QPushButton("Xóa khoảng")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self.delete_range)
        delete_btn.setVisible(has_permission("delete_invoice"))
        filter_bar.addWidget(delete_btn)
        layout.addLayout(filter_bar)

        stat = QHBoxLayout()
        self.total_label = QLabel("Tổng hóa đơn: 0")
        self.revenue_label = QLabel("Doanh thu: 0 đ")
        self.profit_label = QLabel("Lợi nhuận: 0 đ")
        for lbl in [self.total_label, self.revenue_label, self.profit_label]:
            box = QFrame()
            box.setStyleSheet("background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:12px;")
            box_lay = QHBoxLayout(box)
            box_lay.setContentsMargins(14, 10, 14, 10)
            lbl.setStyleSheet("color:#0F172A;font-size:14px;font-weight:900;background:transparent;")
            box_lay.addWidget(lbl)
            stat.addWidget(box)
        layout.addLayout(stat)

        self.table = QTableWidget(0, len(self.COLUMNS) + 1)
        self.table.setHorizontalHeaderLabels([title for _, title in self.COLUMNS] + ["Thao tác"])
        fix_action_table(self.table, len(self.COLUMNS), 300, 60)
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        header.setSectionResizeMode(len(self.COLUMNS), QHeaderView.Fixed)
        self.table.setColumnWidth(0, 135)
        self.table.setColumnWidth(1, 160)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(4, 120)
        self.table.setColumnWidth(5, 120)
        self.table.setColumnWidth(6, 130)
        self.table.setColumnWidth(len(self.COLUMNS), 300)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.verticalHeader().setMinimumSectionSize(64)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.doubleClicked.connect(self.open_selected_detail)
        layout.addWidget(self.table, stretch=1)

    def _date_str(self, widget: QDateEdit):
        return widget.date().toString("yyyy-MM-dd")

    def load_all(self):
        self.search_input.clear()
        self.invoices = filter_invoices_by_date(keyword="")
        self.render_table()

    def load_invoices(self):
        self.invoices = filter_invoices_by_date(
            self._date_str(self.from_date),
            self._date_str(self.to_date),
            self.search_input.text().strip(),
        )
        self.render_table()

    def render_table(self):
        self.table.setRowCount(0)
        total_revenue = 0
        total_profit = 0
        for inv in self.invoices:
            row = self.table.rowCount()
            self.table.insertRow(row)
            total_revenue += float(inv.get("total_amount", 0) or 0)
            total_profit += float(inv.get("profit", 0) or 0)
            values = []
            for key, _ in self.COLUMNS:
                value = inv.get(key, "")
                if key in ("total_amount", "profit"):
                    value = money(value)
                if key == "customer_name" and not value:
                    value = "Khách lẻ"
                values.append(value)
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col in (3, 4, 5, 6):
                    cell.setTextAlignment(Qt.AlignCenter)
                # MODULE47_INVOICE_STATUS_COLOR
                if str(value).lower() in ("cash", "tiền mặt"):
                    cell.setForeground(QColor("#047857"))
                    cell.setBackground(QColor("#ECFDF5"))
                elif str(value).lower() in ("transfer", "bank", "chuyển khoản"):
                    cell.setForeground(QColor("#1D4ED8"))
                    cell.setBackground(QColor("#EFF6FF"))
                self.table.setItem(row, col, cell)

            action_widget = QWidget()
            action_widget.setStyleSheet("background:transparent;")
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(8, 7, 8, 7)
            action_layout.setSpacing(8)
            detail_btn = QPushButton("Chi tiết")
            detail_btn.setObjectName("secondary")
            detail_btn.setFixedSize(80, 40)
            detail_btn.setStyleSheet("QPushButton { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; border-radius:9px; font-weight:800; } QPushButton:hover { background:#F8FAFC; border-color:#94A3B8; }")
            detail_btn.clicked.connect(lambda checked=False, inv=inv: self.show_detail(inv))
            print_btn = QPushButton("In lại")
            print_btn.setObjectName("success")
            print_btn.setFixedSize(76, 40)
            print_btn.setStyleSheet("QPushButton { background:#079455; color:#FFFFFF; border:1px solid #079455; border-radius:9px; font-weight:900; } QPushButton:hover { background:#067647; border-color:#067647; }")
            print_btn.setToolTip("In lại hóa đơn")
            print_btn.clicked.connect(lambda checked=False, inv=inv: self.reprint_invoice(inv))
            return_btn = QPushButton("Trả hàng")
            return_btn.setObjectName("danger")
            return_btn.setFixedSize(92, 40)
            return_btn.setStyleSheet("QPushButton { background:#FFF1F1; color:#C62828; border:1px solid #F5B7B7; border-radius:9px; font-weight:900; } QPushButton:hover { background:#FFE2E2; border-color:#EA9A9A; }")
            return_btn.setVisible(has_permission("return_invoice") and str(inv.get("status", "completed")) != "returned")
            return_btn.clicked.connect(lambda checked=False, inv=inv: self.open_return(inv))
            action_layout.addWidget(detail_btn)
            action_layout.addWidget(print_btn)
            action_layout.addWidget(return_btn)
            self.table.setCellWidget(row, len(self.COLUMNS), action_widget)

        self.total_label.setText(f"Tổng hóa đơn: {len(self.invoices)}")
        self.revenue_label.setText(f"Doanh thu: {money(total_revenue)}")
        if has_permission("view_profit"):
            self.profit_label.setText(f"Lợi nhuận: {money(total_profit)}")
        else:
            self.profit_label.setText("Lợi nhuận: Ẩn theo phân quyền")

    def selected_invoice(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.invoices):
            return None
        return self.invoices[row]

    def open_selected_detail(self):
        inv = self.selected_invoice()
        if inv:
            self.show_detail(inv)

    def show_detail(self, invoice):
        dialog = InvoiceDetailDialog(invoice, self)
        dialog.exec()

    def reprint_invoice(self, invoice):
        try:
            print_invoice(invoice, invoice_items(invoice["id"]))
            QMessageBox.information(self, "In hóa đơn", "Đã gửi lệnh in hóa đơn.")
        except Exception as e:
            QMessageBox.warning(self, "Lỗi in hóa đơn", str(e))

    def open_return(self, invoice):
        dialog=ReturnInvoiceDialog(invoice,self)
        if dialog.exec()==QDialog.Accepted:
            self.load_invoices()

    def delete_range(self):
        if not has_permission("delete_invoice"):
            QMessageBox.warning(self, "Không có quyền", "Chỉ Admin mới được xóa hóa đơn.")
            return
        start = self._date_str(self.from_date)
        end = self._date_str(self.to_date)
        ok = QMessageBox.question(
            self,
            "Xác nhận",
            f"Xóa toàn bộ hóa đơn từ {start} đến {end}?\nThao tác này không thể hoàn tác.",
        )
        if ok != QMessageBox.Yes:
            return
        try:
            remove_invoices_by_range(start, end)
            self.load_invoices()
            QMessageBox.information(self, "Thành công", "Đã xóa hóa đơn trong khoảng thời gian.")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))

    def export_excel(self):
        if not self.invoices:
            QMessageBox.information(self, "Thông báo", "Không có hóa đơn để xuất.")
            return
        default_name = f"hoa_don_chi_tiet_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Lưu Excel", str(Path.home() / "Desktop" / default_name), "Excel (*.xlsx)")
        if not path:
            return
        try:
            export_invoice_items_excel(self.invoices, path)
            QMessageBox.information(self, "Thành công", f"Đã xuất Excel:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi xuất Excel", str(e))
