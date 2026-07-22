from __future__ import annotations

from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QDateEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QFormLayout, QDoubleSpinBox, QTextEdit, QDialogButtonBox,
    QMessageBox, QFrame
)

from services.cashbook_service import create_transaction, list_transactions, summary, cancel_transaction
from services.auth_service import current_user
from ui.ui_polish import apply_dialog_readability
from ui.modern_components import fix_action_table, build_action_cell


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


class TransactionDialog(QDialog):
    def __init__(self, transaction_type="receipt", parent=None):
        super().__init__(parent)
        self.transaction_type = transaction_type
        self.setWindowTitle("Lập phiếu thu" if transaction_type == "receipt" else "Lập phiếu chi")
        self.resize(520, 430)
        apply_dialog_readability(self)
        root = QVBoxLayout(self)
        form = QFormLayout(); form.setSpacing(13); root.addLayout(form)
        self.amount = QDoubleSpinBox(); self.amount.setDecimals(0); self.amount.setMaximum(999999999999); self.amount.setSingleStep(10000)
        self.category = QComboBox(); self.category.setEditable(True)
        categories = (["Thu nợ khách hàng", "Thu khác", "Bổ sung quỹ", "Hoàn ứng"] if transaction_type == "receipt"
                      else ["Trả nợ nhà cung cấp", "Chi vận chuyển", "Chi điện nước", "Chi lương", "Chi khác", "Rút quỹ"])
        self.category.addItems(categories)
        self.method = QComboBox(); self.method.addItem("Tiền mặt", "cash"); self.method.addItem("Chuyển khoản", "bank"); self.method.addItem("Thẻ", "card"); self.method.addItem("Khác", "other")
        self.description = QLineEdit(); self.description.setPlaceholderText("Nội dung thu/chi")
        self.reference = QLineEdit(); self.reference.setPlaceholderText("Số chứng từ tham chiếu (không bắt buộc)")
        self.note = QTextEdit(); self.note.setMaximumHeight(90); self.note.setPlaceholderText("Ghi chú bổ sung")
        form.addRow("Số tiền", self.amount); form.addRow("Nhóm", self.category); form.addRow("Hình thức", self.method)
        form.addRow("Nội dung", self.description); form.addRow("Tham chiếu", self.reference); form.addRow("Ghi chú", self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Lưu phiếu")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); root.addWidget(buttons)

    def accept(self):
        if self.amount.value() <= 0:
            QMessageBox.warning(self, "Thiếu dữ liệu", "Số tiền phải lớn hơn 0."); return
        if not self.description.text().strip():
            QMessageBox.warning(self, "Thiếu dữ liệu", "Vui lòng nhập nội dung thu/chi."); return
        super().accept()

    def values(self):
        return {
            "transaction_type": self.transaction_type,
            "amount": self.amount.value(),
            "category": self.category.currentText(),
            "description": self.description.text(),
            "payment_method": self.method.currentData(),
            "reference_number": self.reference.text(),
            "note": self.note.toPlainText(),
        }


class CashbookPage(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self._build()
        self.refresh()

    def _card(self, title):
        frame = QFrame(); frame.setObjectName("summaryCard")
        lay = QVBoxLayout(frame); lay.setContentsMargins(16, 13, 16, 13); lay.setSpacing(4)
        caption = QLabel(title); caption.setObjectName("cardCaption")
        value = QLabel("0 đ"); value.setObjectName("cardValue")
        lay.addWidget(caption); lay.addWidget(value)
        return frame, value

    def _build(self):
        self.setStyleSheet("""
            QWidget{background:#F8FAFC;color:#0F172A}
            QLabel#pageTitle{font-size:24px;font-weight:900}
            QLabel#pageSub{color:#64748B}
            QFrame#summaryCard{background:white;border:1px solid #E2E8F0;border-radius:12px}
            QLabel#cardCaption{color:#64748B;font-weight:700}
            QLabel#cardValue{font-size:21px;font-weight:900;color:#0F172A}
            QLineEdit,QComboBox,QDateEdit,QDoubleSpinBox,QTextEdit{background:white;border:1px solid #CBD5E1;border-radius:8px;padding:8px;min-height:30px}
            QPushButton{min-height:36px;padding:7px 14px;font-weight:800;border-radius:8px}
            QPushButton#receiptButton{background:#0F9D70;color:white;border:1px solid #0B7C59}
            QPushButton#paymentButton{background:#DC2626;color:white;border:1px solid #B91C1C}
            QTableWidget{background:white;border:1px solid #E2E8F0;border-radius:10px;gridline-color:#E2E8F0}
            QHeaderView::section{background:#EFF6FF;padding:10px;font-weight:900;border:none;border-bottom:1px solid #CBD5E1}
        """)
        root = QVBoxLayout(self); root.setContentsMargins(22, 22, 22, 22); root.setSpacing(14)
        cards = QHBoxLayout(); self.receipt_card,self.receipt_value=self._card("Tổng thu"); self.payment_card,self.payment_value=self._card("Tổng chi"); self.balance_card,self.balance_value=self._card("Chênh lệch thu - chi")
        cards.addWidget(self.receipt_card); cards.addWidget(self.payment_card); cards.addWidget(self.balance_card); root.addLayout(cards)
        tools = QHBoxLayout(); self.search = QLineEdit(); self.search.setPlaceholderText("Tìm mã phiếu, nhóm, nội dung hoặc tham chiếu..."); self.search.returnPressed.connect(self.refresh)
        self.type_filter = QComboBox(); self.type_filter.addItem("Tất cả thu/chi", "all"); self.type_filter.addItem("Phiếu thu", "receipt"); self.type_filter.addItem("Phiếu chi", "payment"); self.type_filter.currentIndexChanged.connect(self.refresh)
        self.method_filter = QComboBox(); self.method_filter.addItem("Mọi hình thức", "all"); self.method_filter.addItem("Tiền mặt", "cash"); self.method_filter.addItem("Chuyển khoản", "bank"); self.method_filter.addItem("Thẻ", "card"); self.method_filter.currentIndexChanged.connect(self.refresh)
        self.from_date = QDateEdit(); self.from_date.setCalendarPopup(True); self.from_date.setDisplayFormat("dd/MM/yyyy"); self.from_date.setDate(QDate.currentDate().addMonths(-1))
        self.to_date = QDateEdit(); self.to_date.setCalendarPopup(True); self.to_date.setDisplayFormat("dd/MM/yyyy"); self.to_date.setDate(QDate.currentDate())
        refresh = QPushButton("Làm mới"); refresh.clicked.connect(self.refresh)
        receive = QPushButton("+ Lập phiếu thu"); receive.setObjectName("receiptButton"); receive.clicked.connect(lambda: self.add_transaction("receipt"))
        payment = QPushButton("− Lập phiếu chi"); payment.setObjectName("paymentButton"); payment.clicked.connect(lambda: self.add_transaction("payment"))
        tools.addWidget(self.search, 1); tools.addWidget(self.type_filter); tools.addWidget(self.method_filter); tools.addWidget(self.from_date); tools.addWidget(self.to_date); tools.addWidget(refresh); tools.addWidget(receive); tools.addWidget(payment); root.addLayout(tools)
        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(["Thời gian","Mã phiếu","Loại","Nhóm","Nội dung","Hình thức","Thu","Chi","Người tạo","Thao tác"])
        header = self.table.horizontalHeader(); header.setMinimumHeight(44)
        for col in range(10): header.setSectionResizeMode(col, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        widths = {0:155,1:150,2:85,3:155,5:115,6:115,7:115,8:105,9:100}
        for c,w in widths.items(): self.table.setColumnWidth(c,w)
        self.table.setAlternatingRowColors(True); self.table.setSelectionBehavior(QTableWidget.SelectRows); self.table.verticalHeader().setDefaultSectionSize(56)
        fix_action_table(self.table, 9, 100, 56); root.addWidget(self.table, 1)

    def _dates(self):
        return self.from_date.date().toString("yyyy-MM-dd"), self.to_date.date().toString("yyyy-MM-dd")

    def refresh(self):
        start, end = self._dates()
        data = summary(start, end); self.receipt_value.setText(money(data["receipts"])); self.payment_value.setText(money(data["payments"])); self.balance_value.setText(money(data["balance"]))
        self.rows = list_transactions(self.search.text(), self.type_filter.currentData(), self.method_filter.currentData(), start, end)
        method_names = {"cash":"Tiền mặt","bank":"Chuyển khoản","card":"Thẻ","other":"Khác"}
        self.table.setRowCount(0)
        for r, row in enumerate(self.rows):
            self.table.insertRow(r)
            is_receipt = row.get("transaction_type") == "receipt"
            values = [row.get("created_at",""), row.get("transaction_number",""), "Phiếu thu" if is_receipt else "Phiếu chi", row.get("category",""), row.get("description",""), method_names.get(row.get("payment_method"),"Khác"), money(row.get("amount",0)) if is_receipt else "", "" if is_receipt else money(row.get("amount",0)), row.get("created_by","")]
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value)); item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if c in (6,7): item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r,c,item)
            cancel = QPushButton("Hủy"); cancel.setEnabled(row.get("reference_type") in ("manual", "")); cancel.clicked.connect(lambda _=False, x=row: self.cancel(x))
            self.table.setCellWidget(r,9,build_action_cell([cancel], margins=(6,6,6,6), spacing=0, min_height=52))

    def add_transaction(self, transaction_type):
        dialog = TransactionDialog(transaction_type, self)
        if dialog.exec() == QDialog.Accepted:
            try:
                number = create_transaction(**dialog.values())
                self.refresh(); QMessageBox.information(self, "Thành công", f"Đã lưu {'phiếu thu' if transaction_type=='receipt' else 'phiếu chi'} {number}.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi", str(exc))

    def cancel(self, row):
        if QMessageBox.question(self, "Xác nhận", f"Hủy giao dịch {row.get('transaction_number')}?\nGiao dịch vẫn được giữ để truy vết.") != QMessageBox.Yes:
            return
        try:
            cancel_transaction(row["id"], "Hủy từ màn hình Sổ quỹ")
            self.refresh(); QMessageBox.information(self, "Đã hủy", "Giao dịch đã được hủy và vẫn giữ lịch sử.")
        except Exception as exc:
            QMessageBox.critical(self, "Không thể hủy", str(exc))
