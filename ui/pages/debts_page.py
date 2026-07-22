from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox, QDoubleSpinBox, QTabWidget, QCheckBox,
    QDateEdit, QFileDialog
)
from services.customer_service import list_customers
from services.supplier_service import list_suppliers
from services.debt_service import (
    list_debts, debt_summary, create_debt, record_payment, payment_history,
    export_customer_debt_detail_xlsx,
)
from ui.ui_polish import apply_dialog_readability
from ui.modern_components import fix_action_table, build_action_cell, build_action_cell


def money(v):
    try: return f"{float(v):,.0f} đ"
    except Exception: return "0 đ"


class NewDebtDialog(QDialog):
    def __init__(self, kind, parent=None):
        super().__init__(parent); self.kind=kind
        apply_dialog_readability(self)
        self.setWindowTitle("Tạo công nợ"); self.resize(500, 390)
        lay=QVBoxLayout(self); form=QFormLayout(); form.setSpacing(12); lay.addLayout(form)
        self.party=QComboBox(); self.parties=list_customers("") if kind=="customer" else list_suppliers("")
        for x in self.parties: self.party.addItem(f'{x.get("name","")} - {x.get("phone","")}', x)
        self.ref=QLineEdit(); self.ref.setPlaceholderText("Số hóa đơn" if kind=="customer" else "Số phiếu nhập")
        self.total=QDoubleSpinBox(); self.total.setMaximum(999999999999); self.total.setDecimals(0); self.total.setSingleStep(10000)
        self.paid=QDoubleSpinBox(); self.paid.setMaximum(999999999999); self.paid.setDecimals(0); self.paid.setSingleStep(10000)
        self.note=QLineEdit()
        form.addRow("Khách hàng" if kind=="customer" else "Nhà cung cấp", self.party)
        form.addRow("Tham chiếu", self.ref); form.addRow("Tổng công nợ", self.total)
        form.addRow("Đã trả ban đầu", self.paid); form.addRow("Ghi chú", self.note)
        btn=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
        btn.button(QDialogButtonBox.Save).setText("Lưu công nợ"); btn.button(QDialogButtonBox.Cancel).setText("Hủy")
        btn.accepted.connect(self.accept); btn.rejected.connect(self.reject); lay.addWidget(btn)
    def accept(self):
        if self.party.currentIndex()<0: QMessageBox.warning(self,"Thiếu dữ liệu","Chưa có đối tượng công nợ."); return
        if self.total.value()<=0 or self.paid.value()>self.total.value(): QMessageBox.warning(self,"Sai dữ liệu","Kiểm tra tổng nợ và số đã trả."); return
        super().accept()
    def data(self):
        x=self.party.currentData()
        return x, self.ref.text(), self.total.value(), self.paid.value(), self.note.text()


class PayDialog(QDialog):
    def __init__(self, debt, parent=None):
        super().__init__(parent); self.setWindowTitle("Thanh toán công nợ"); self.resize(440,280)
        apply_dialog_readability(self)
        lay=QVBoxLayout(self); form=QFormLayout(); lay.addLayout(form)
        form.addRow("Đối tượng", QLabel(str(debt.get("party_name",""))))
        form.addRow("Còn nợ", QLabel(money(debt.get("remaining_amount",0))))
        self.amount=QDoubleSpinBox(); self.amount.setMaximum(float(debt.get("remaining_amount",0))); self.amount.setDecimals(0); self.amount.setValue(float(debt.get("remaining_amount",0)))
        self.method=QComboBox(); self.method.addItem("Tiền mặt","cash"); self.method.addItem("Chuyển khoản","bank")
        self.note=QLineEdit()
        form.addRow("Số tiền trả",self.amount); form.addRow("Hình thức",self.method); form.addRow("Ghi chú",self.note)
        btn=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); btn.button(QDialogButtonBox.Save).setText("Ghi nhận")
        btn.accepted.connect(self.accept); btn.rejected.connect(self.reject); lay.addWidget(btn)


class HistoryDialog(QDialog):
    def __init__(self, kind, debt, parent=None):
        super().__init__(parent); self.setWindowTitle("Lịch sử thanh toán"); self.resize(700,420)
        apply_dialog_readability(self)
        lay=QVBoxLayout(self); lay.addWidget(QLabel(f'LỊCH SỬ - {debt.get("party_name","")}'))
        t=QTableWidget(0,4); t.setHorizontalHeaderLabels(["Thời gian","Số tiền","Hình thức","Ghi chú"]); t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r,x in enumerate(payment_history(kind,debt["id"])):
            t.insertRow(r)
            vals=[x.get("created_at",""),money(x.get("amount",0)),"Tiền mặt" if x.get("payment_method")=="cash" else "Chuyển khoản",x.get("note","")]
            for c,v in enumerate(vals): t.setItem(r,c,QTableWidgetItem(str(v)))
        lay.addWidget(t)


class ExportCustomerDebtDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.setWindowTitle("Xuất công nợ chi tiết khách hàng")
        self.resize(560, 300)
        lay = QVBoxLayout(self)
        form = QFormLayout(); form.setSpacing(12); lay.addLayout(form)

        self.customer = QComboBox()
        self.customers = list_customers("")
        for item in self.customers:
            self.customer.addItem(f'{item.get("name","")} - {item.get("phone","")}', item)

        today = QDate.currentDate()
        self.date_from = QDateEdit(today.addMonths(-1))
        self.date_to = QDateEdit(today)
        for widget in (self.date_from, self.date_to):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("dd/MM/yyyy")
            widget.setMinimumHeight(38)

        form.addRow("Khách hàng", self.customer)
        form.addRow("Từ ngày", self.date_from)
        form.addRow("Đến ngày", self.date_to)
        note = QLabel("File Excel gồm nợ đầu kỳ, phát sinh ghi nợ/ghi có, nợ cuối kỳ và chi tiết sản phẩm theo từng hóa đơn.")
        note.setWordWrap(True); note.setStyleSheet("color:#475569;padding:8px 0;")
        lay.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Chọn nơi lưu và xuất")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def accept(self):
        if self.customer.currentIndex() < 0:
            QMessageBox.warning(self, "Thiếu dữ liệu", "Chưa có khách hàng để xuất công nợ.")
            return
        if self.date_from.date() > self.date_to.date():
            QMessageBox.warning(self, "Sai thời gian", "Từ ngày không được lớn hơn đến ngày.")
            return
        super().accept()

    def data(self):
        return (self.customer.currentData(),
                self.date_from.date().toString("yyyy-MM-dd"),
                self.date_to.date().toString("yyyy-MM-dd"))


class DebtTab(QWidget):
    def __init__(self, kind):
        super().__init__(); self.kind=kind; self.rows=[]; self._build(); self.refresh()
    def _build(self):
        lay=QVBoxLayout(self); lay.setContentsMargins(0,14,0,0); lay.setSpacing(12)
        self.summary=QLabel(); self.summary.setStyleSheet("font-size:16px;font-weight:800;color:#0F172A;padding:12px;background:white;border:1px solid #E2E8F0;border-radius:10px;")
        lay.addWidget(self.summary)
        tools=QHBoxLayout(); self.search=QLineEdit(); self.search.setPlaceholderText("Tìm theo tên hoặc số chứng từ..."); self.search.returnPressed.connect(self.refresh)
        self.open_only=QCheckBox("Chỉ còn nợ"); self.open_only.setChecked(True); self.open_only.stateChanged.connect(self.refresh)
        add=QPushButton("Tạo công nợ")
        add.setObjectName("createDebtButton")
        add.setMinimumSize(132,44)
        add.setStyleSheet("""
            QPushButton#createDebtButton {
                background:#2563EB;
                color:#FFFFFF;
                border:1px solid #1D4ED8;
                border-radius:9px;
                font-size:13px;
                font-weight:900;
                padding:8px 14px;
            }
            QPushButton#createDebtButton:hover {
                background:#1D4ED8;
                border-color:#1E40AF;
            }
            QPushButton#createDebtButton:pressed {
                background:#1E40AF;
            }
            QPushButton#createDebtButton:disabled {
                background:#D7E3F4;
                color:#17365D;
                border:1px solid #6F8FB8;
                font-weight:900;
            }
        """)
        add.clicked.connect(self.add_debt)
        export_btn = None
        if self.kind == "customer":
            export_btn = QPushButton("Xuất công nợ chi tiết")
            export_btn.setMinimumSize(176, 44)
            export_btn.setStyleSheet("QPushButton{background:#FFFFFF;color:#1D4ED8;border:1px solid #1D4ED8;border-radius:9px;font-size:13px;font-weight:900;padding:8px 14px;} QPushButton:hover{background:#EFF6FF;} QPushButton:pressed{background:#DBEAFE;}")
            export_btn.clicked.connect(self.export_detail)
        tools.addWidget(self.search,1); tools.addWidget(self.open_only)
        if export_btn: tools.addWidget(export_btn)
        tools.addWidget(add); lay.addLayout(tools)
        self.table=QTableWidget(0,7); self.table.setHorizontalHeaderLabels(["Đối tượng","Tham chiếu","Tổng nợ","Đã trả","Còn nợ","Ngày tạo","Thao tác"])
        header=self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0,QHeaderView.Stretch)
        header.setSectionResizeMode(1,QHeaderView.Fixed)
        header.setSectionResizeMode(2,QHeaderView.Fixed)
        header.setSectionResizeMode(3,QHeaderView.Fixed)
        header.setSectionResizeMode(4,QHeaderView.Fixed)
        header.setSectionResizeMode(5,QHeaderView.Fixed)
        header.setSectionResizeMode(6,QHeaderView.Fixed)
        self.table.setColumnWidth(1,130)
        self.table.setColumnWidth(2,120)
        self.table.setColumnWidth(3,120)
        self.table.setColumnWidth(4,120)
        self.table.setColumnWidth(5,170)
        self.table.setColumnWidth(6,220)
        self.table.setAlternatingRowColors(True); fix_action_table(self.table, 6, 220, 64)
        lay.addWidget(self.table,1)
    def refresh(self):
        s=debt_summary(self.kind); self.summary.setText(f'Tổng khoản: {s["count"]}     Tổng công nợ: {money(s["total"])}     Đã thanh toán: {money(s["paid"])}     CÒN NỢ: {money(s["remaining"])}')
        self.rows=list_debts(self.kind,self.search.text(),self.open_only.isChecked()); self.table.setRowCount(0)
        for r,x in enumerate(self.rows):
            self.table.insertRow(r); vals=[x.get("party_name",""),x.get("reference_no",""),money(x.get("total_amount",0)),money(x.get("paid_amount",0)),money(x.get("remaining_amount",0)),x.get("created_at","")]
            for c,v in enumerate(vals):
                it=QTableWidgetItem(str(v)); it.setFlags(it.flags() & ~Qt.ItemIsEditable); self.table.setItem(r,c,it)
            pay=QPushButton("Trả nợ"); pay.setObjectName("primaryAction"); pay.setFixedSize(94,42); pay.setStyleSheet("QPushButton{background:#1D4ED8;color:#FFFFFF;border:1px solid #1E40AF;border-radius:9px;font-size:13px;font-weight:900;padding:7px 10px;} QPushButton:hover{background:#1E40AF;color:#FFFFFF;} QPushButton:pressed{background:#1E3A8A;color:#FFFFFF;} QPushButton:disabled{background:#CBD5E1;color:#475569;border-color:#94A3B8;}"); pay.setEnabled(float(x.get("remaining_amount",0))>0); pay.clicked.connect(lambda _=False,d=x:self.pay(d))
            hist=QPushButton("Lịch sử"); hist.setObjectName("secondaryAction"); hist.setFixedSize(94,42); hist.setStyleSheet("QPushButton{background:#FFFFFF;color:#0F172A;border:1px solid #64748B;border-radius:9px;font-size:13px;font-weight:900;padding:7px 10px;} QPushButton:hover{background:#EFF6FF;border-color:#1D4ED8;color:#1D4ED8;} QPushButton:pressed{background:#DBEAFE;color:#1E3A8A;}"); hist.clicked.connect(lambda _=False,d=x:HistoryDialog(self.kind,d,self).exec())
            self.table.setCellWidget(r,6,build_action_cell([pay,hist], margins=(8,8,8,8), spacing=10, min_height=60))

    def export_detail(self):
        dialog = ExportCustomerDebtDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        customer, date_from, date_to = dialog.data()
        safe_name = "".join(ch for ch in str(customer.get("name") or "KhachHang") if ch.isalnum() or ch in " _-").strip().replace(" ", "_")
        suggested = f"CongNoChiTiet_{safe_name}_{date_from.replace('-', '')}_{date_to.replace('-', '')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Lưu file công nợ chi tiết", suggested, "Excel Workbook (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            _, report = export_customer_debt_detail_xlsx(customer["id"], date_from, date_to, path)
            QMessageBox.information(
                self, "Xuất thành công",
                f"Đã xuất file công nợ chi tiết.\n\nNợ đầu kỳ: {money(report['opening'])}\n"
                f"Ghi nợ trong kỳ: {money(report['period_debit'])}\n"
                f"Ghi có trong kỳ: {money(report['period_credit'])}\n"
                f"Nợ cuối kỳ: {money(report['closing'])}\n\n{path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Không thể xuất Excel", str(exc))

    def add_debt(self):
        d=NewDebtDialog(self.kind,self)
        if d.exec()==QDialog.Accepted:
            try:
                x,ref,total,paid,note=d.data(); create_debt(self.kind,x["id"],x["name"],ref,total,paid,note); self.refresh()
            except Exception as e: QMessageBox.critical(self,"Lỗi",str(e))
    def pay(self,debt):
        d=PayDialog(debt,self)
        if d.exec()==QDialog.Accepted:
            try:
                record_payment(self.kind,debt["id"],d.amount.value(),d.method.currentData(),d.note.text()); self.refresh(); QMessageBox.information(self,"Thành công","Đã ghi nhận thanh toán công nợ.")
            except Exception as e: QMessageBox.critical(self,"Lỗi",str(e))


class DebtsPage(QWidget):
    def __init__(self):
        super().__init__(); self.setStyleSheet("QWidget{background:#F8FAFC} QLineEdit,QComboBox,QDoubleSpinBox{background:white;border:1px solid #CBD5E1;border-radius:8px;padding:8px;min-height:30px} QPushButton{padding:8px 12px;font-weight:700} QPushButton:disabled{background:#E2E8F0;color:#334155;border:1px solid #94A3B8} QTableWidget{background:white;border:1px solid #E2E8F0} QHeaderView::section{background:#EFF6FF;padding:9px;font-weight:800}")
        lay=QVBoxLayout(self); lay.setContentsMargins(22,22,22,22)
        self.tabs=QTabWidget(); self.customer_tab=DebtTab("customer"); self.supplier_tab=DebtTab("supplier")
        self.tabs.addTab(self.customer_tab,"Khách hàng nợ"); self.tabs.addTab(self.supplier_tab,"Nợ nhà cung cấp"); lay.addWidget(self.tabs,1)
    def refresh_all(self):
        self.customer_tab.refresh(); self.supplier_tab.refresh()
