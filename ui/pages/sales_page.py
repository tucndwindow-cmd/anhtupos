from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLineEdit, QPushButton, QLabel,
    QScrollArea, QFrame, QGridLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QListWidget, QListWidgetItem, QComboBox,
    QAbstractItemView, QSpinBox, QDialog, QFormLayout, QDialogButtonBox,
    QTextEdit, QSizePolicy
)
from services.sales_service import (
    search_products,
    find_product_by_barcode,
    find_customer,
    create_invoice,
    product_units,
    invoice_items,
)
from services.print_service import print_invoice
from services.activity_service import log_activity
from ui.ui_polish import apply_dialog_readability
from core.paths import DATA_DIR, ensure_app_dirs
from core.session_recovery import (
    save_sales_draft, load_sales_draft, clear_sales_draft, previous_run_was_unclean
)
import json
from datetime import datetime


def fmt(n):
    try:
        return f"{int(float(n)):,} đ"
    except Exception:
        return "0 đ"


def qty_text(n):
    try:
        value = float(n or 0)
        if value.is_integer():
            return str(int(value))
        return f"{value:g}"
    except Exception:
        return "0"


class ProductCard(QFrame):
    def __init__(self, product, on_add):
        super().__init__()
        self.product = product
        self.on_add = on_add
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("productCard")
        self.setStyleSheet("""
            QFrame#productCard {
                background:#FFFFFF;
                border:1px solid #E2E8F0;
                border-radius:16px;
            }
            QFrame#productCard:hover {
                border:1px solid #2563EB;
                background:#F8FAFF;
            }
            QLabel { background:transparent; border:none; }
            QLabel#name { color:#0F172A; font-size:14px; font-weight:900; }
            QLabel#meta { color:#64748B; font-size:11px; font-weight:700; }
            QLabel#price { color:#2563EB; font-size:19px; font-weight:900; }
            QLabel#stock { color:#059669; font-size:12px; font-weight:800; }
            QLabel#icon {
                background:#EFF6FF;
                color:#1D4ED8;
                border-radius:18px;
                font-size:24px;
            }
            QPushButton {
                background:#2563EB; color:#FFFFFF; border:none;
                border-radius:10px; padding:8px; font-weight:900;
            }
            QPushButton:hover { background:#1D4ED8; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        icon = QLabel("□")
        icon.setObjectName("icon")
        icon.setAlignment(Qt.AlignCenter)
        icon.setFixedSize(36, 36)
        top.addWidget(icon)
        top.addStretch()
        sku = QLabel(str(product.get("sku") or ""))
        sku.setObjectName("meta")
        sku.setAlignment(Qt.AlignRight)
        top.addWidget(sku)
        layout.addLayout(top)

        name = QLabel(product.get("name", ""))
        name.setObjectName("name")
        name.setWordWrap(True)
        layout.addWidget(name)

        price = QLabel(fmt(product.get("selling_price", 0)))
        price.setObjectName("price")
        layout.addWidget(price)

        stock = QLabel(f"Tồn: {qty_text(product.get('stock', 0))} {product.get('unit', '')}")
        stock.setObjectName("stock")
        layout.addWidget(stock)

        layout.addStretch()
        btn = QPushButton("+ Thêm")
        btn.clicked.connect(lambda: self.on_add(self.product))
        layout.addWidget(btn)

    def mouseDoubleClickEvent(self, event):
        self.on_add(self.product)
        super().mouseDoubleClickEvent(event)


class CheckoutDialog(QDialog):
    PAYMENT_LABELS = {
        "cash": "Tiền mặt",
        "transfer": "Chuyển khoản",
        "card": "Quẹt thẻ / ví điện tử",
        "debt": "Công nợ",
    }

    def __init__(self, total, customer=None, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.setWindowTitle("Thanh toán đa phương thức")
        self.setMinimumWidth(620)
        self.total = float(total or 0)
        self.customer = customer
        self.result_data = None
        self.setStyleSheet("""
            QDialog { background:#F8FAFC; color:#0F172A; }
            QLabel#title { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#total { font-size:32px; color:#2563EB; font-weight:900; }
            QLabel#final { font-size:25px; color:#DC2626; font-weight:900; }
            QLabel#ok { color:#059669; font-weight:900; font-size:14px; }
            QLabel#bad { color:#DC2626; font-weight:900; font-size:14px; }
            QLineEdit, QTextEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:10px; padding:10px; min-height:28px;
            }
            QPushButton#quick {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:10px; padding:9px 12px; font-weight:800;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        title = QLabel("THANH TOÁN")
        title.setObjectName("title")
        layout.addWidget(title)
        total_label = QLabel(fmt(self.total))
        total_label.setObjectName("total")
        layout.addWidget(total_label)

        form = QFormLayout(); form.setSpacing(10)
        self.discount = QLineEdit("0")
        self.final_label = QLabel(fmt(self.total)); self.final_label.setObjectName("final")
        self.cash = QLineEdit(str(int(self.total)))
        self.transfer = QLineEdit("0")
        self.card = QLineEdit("0")
        self.debt = QLineEdit("0")
        self.change = QLabel("0 đ")
        self.change.setStyleSheet("color:#059669;font-weight:900;font-size:18px;")
        self.balance = QLabel("Đã phân bổ đủ")
        self.balance.setObjectName("ok")
        self.note = QTextEdit(); self.note.setFixedHeight(70)
        form.addRow("Giảm giá", self.discount)
        form.addRow("Phải thu", self.final_label)
        form.addRow("Tiền mặt", self.cash)
        form.addRow("Chuyển khoản", self.transfer)
        form.addRow("Thẻ / ví", self.card)
        form.addRow("Công nợ", self.debt)
        form.addRow("Tiền thối", self.change)
        form.addRow("Cân đối", self.balance)
        form.addRow("Ghi chú", self.note)
        layout.addLayout(form)

        quick = QHBoxLayout()
        for label, method in [
            ("Tiền mặt toàn bộ", "cash"),
            ("Chuyển khoản toàn bộ", "transfer"),
            ("Thẻ toàn bộ", "card"),
            ("Ghi nợ toàn bộ", "debt"),
        ]:
            btn=QPushButton(label); btn.setObjectName("quick")
            btn.clicked.connect(lambda checked=False, m=method: self.fill_all(m))
            quick.addWidget(btn)
        layout.addLayout(quick)

        for widget in (self.discount,self.cash,self.transfer,self.card,self.debt):
            widget.textChanged.connect(self.update_totals)
        buttons=QDialogButtonBox()
        save=buttons.addButton("Lưu hóa đơn",QDialogButtonBox.AcceptRole)
        cancel=buttons.addButton("Hủy",QDialogButtonBox.RejectRole)
        save.clicked.connect(self.accept_payment); cancel.clicked.connect(self.reject)
        layout.addWidget(buttons)
        self.update_totals()

    @staticmethod
    def _num(widget):
        try:
            return float(widget.text().replace(",","").replace(".","") or 0)
        except Exception:
            return 0.0

    def final_total(self):
        return max(0.0, self.total - self._num(self.discount))

    def fill_all(self, method):
        amount = int(self.final_total())
        self.cash.setText(str(amount if method=="cash" else 0))
        self.transfer.setText(str(amount if method=="transfer" else 0))
        self.card.setText(str(amount if method=="card" else 0))
        self.debt.setText(str(amount if method=="debt" else 0))

    def update_totals(self):
        final = self.final_total()
        self.final_label.setText(fmt(final))
        amounts = [self._num(w) for w in (self.cash,self.transfer,self.card,self.debt)]
        allocated = sum(amounts)
        change = max(0.0, allocated-final)
        missing = final-allocated
        self.change.setText(fmt(change))
        if abs(missing) < 0.01 or allocated >= final:
            self.balance.setText("Đã phân bổ đủ" if change <= 0 else f"Dư {fmt(change)}")
            self.balance.setObjectName("ok")
            self.balance.setStyleSheet("color:#059669;font-weight:900;font-size:14px;")
        else:
            self.balance.setText(f"Còn thiếu {fmt(missing)}")
            self.balance.setObjectName("bad")
            self.balance.setStyleSheet("color:#DC2626;font-weight:900;font-size:14px;")

    def accept_payment(self):
        discount=self._num(self.discount)
        if discount < 0 or discount > self.total:
            QMessageBox.warning(self,"Giảm giá","Giảm giá không hợp lệ."); return
        final=self.final_total()
        raw={
            "cash":self._num(self.cash), "transfer":self._num(self.transfer),
            "card":self._num(self.card), "debt":self._num(self.debt),
        }
        if any(value < 0 for value in raw.values()):
            QMessageBox.warning(self,"Thanh toán","Số tiền không được âm."); return
        allocated=sum(raw.values())
        if allocated + 0.01 < final:
            QMessageBox.warning(self,"Thiếu tiền",f"Còn thiếu {fmt(final-allocated)}."); return
        if raw["debt"] > 0 and not self.customer:
            QMessageBox.warning(self,"Thiếu khách hàng","Có phần công nợ nên phải chọn khách hàng."); return
        # Phần vượt chỉ được coi là tiền thối từ tiền mặt.
        change=max(0.0,allocated-final)
        if change > raw["cash"] + 0.01:
            QMessageBox.warning(self,"Thanh toán","Số tiền dư phải nằm trong phần tiền mặt."); return
        effective=dict(raw)
        effective["cash"] = max(0.0, effective["cash"]-change)
        splits=[{"method":m,"amount":a} for m,a in effective.items() if a > 0.001]
        methods=[item["method"] for item in splits]
        payment_method=methods[0] if len(methods)==1 else "mixed"
        paid_amount=final-effective.get("debt",0.0)
        self.result_data={
            "original_amount":self.total, "discount_amount":discount,
            "total":final, "paid_amount":paid_amount,
            "change_amount":change, "payment_method":payment_method,
            "payment_splits":splits, "note":self.note.toPlainText().strip(),
        }
        self.accept()


class PaymentSuccessDialog(QDialog):
    def __init__(self, invoice, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.invoice = invoice
        self.should_print = False
        self.setWindowTitle("Thanh toán thành công")
        self.setMinimumWidth(470)
        self.setStyleSheet("""
            QDialog { background:#F8FAFC; }
            QLabel#title { font-size:22px; font-weight:900; color:#10B981; }
            QLabel#amount { font-size:28px; font-weight:900; color:#2563EB; }
            QPushButton#print { background:#2563EB; color:white; }
            QPushButton#done { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(13)

        title = QLabel("THANH TOÁN THÀNH CÔNG")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        inv_no = QLabel(f"Hóa đơn: {invoice.get('invoice_number', '')}")
        inv_no.setAlignment(Qt.AlignCenter)
        inv_no.setStyleSheet("font-size:16px; font-weight:800;")
        layout.addWidget(inv_no)

        amount = QLabel(fmt(invoice.get("total_amount", 0)))
        amount.setObjectName("amount")
        amount.setAlignment(Qt.AlignCenter)
        layout.addWidget(amount)

        actions = QHBoxLayout()
        print_btn = QPushButton("IN HÓA ĐƠN")
        print_btn.setObjectName("print")
        print_btn.clicked.connect(self.accept_print)
        done_btn = QPushButton("HOÀN TẤT")
        done_btn.setObjectName("done")
        done_btn.clicked.connect(self.accept)
        actions.addWidget(print_btn)
        actions.addWidget(done_btn)
        layout.addLayout(actions)
        apply_dialog_readability(self)

    def accept_print(self):
        self.should_print = True
        self.accept()


class HeldOrdersDialog(QDialog):
    def __init__(self, orders, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.setWindowTitle("Đơn đang giữ")
        self.setMinimumSize(620, 420)
        self.selected_order = None
        layout = QVBoxLayout(self)
        title = QLabel("ĐƠN ĐANG GIỮ")
        title.setStyleSheet("font-size:22px;font-weight:900;color:#0F172A;")
        layout.addWidget(title)
        self.list = QListWidget()
        for order in orders:
            total = sum(float(x.get("subtotal", 0) or 0) for x in order.get("cart", []))
            item = QListWidgetItem(f"{order.get('name','Đơn giữ')}  •  {len(order.get('cart',[]))} dòng  •  {fmt(total)}  •  {order.get('created_at','')}")
            item.setData(Qt.UserRole, order)
            self.list.addItem(item)
        self.list.itemDoubleClicked.connect(self.restore_selected)
        layout.addWidget(self.list, 1)
        row = QHBoxLayout()
        delete_btn = QPushButton("Xóa đơn giữ")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self.delete_selected)
        restore_btn = QPushButton("Khôi phục đơn")
        restore_btn.setObjectName("pay")
        restore_btn.clicked.connect(self.restore_selected)
        close_btn = QPushButton("Đóng")
        close_btn.clicked.connect(self.reject)
        row.addWidget(delete_btn)
        row.addStretch()
        row.addWidget(close_btn)
        row.addWidget(restore_btn)
        layout.addLayout(row)
        apply_dialog_readability(self)

    def restore_selected(self, *_):
        item = self.list.currentItem()
        if not item:
            QMessageBox.information(self, "Đơn đang giữ", "Hãy chọn một đơn để khôi phục.")
            return
        self.selected_order = item.data(Qt.UserRole)
        self.accept()

    def delete_selected(self):
        row = self.list.currentRow()
        if row < 0:
            return
        if QMessageBox.question(self, "Xóa đơn giữ", "Xóa đơn đang giữ này?") == QMessageBox.Yes:
            self.list.takeItem(row)

    def remaining_orders(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]


class SalesPage(QWidget):
    title = "Bán hàng"
    sale_completed = Signal()

    def __init__(self):
        super().__init__()
        self.cart = []
        self.products = []
        self.selected_customer = None
        ensure_app_dirs()
        self.held_orders_file = DATA_DIR / "held_sales.json"
        self._build()
        self._install_shortcuts()
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(350)
        self._draft_timer.timeout.connect(self._persist_draft)
        self.load_products()
        QTimer.singleShot(0, self._offer_draft_restore)

    def _schedule_draft_save(self):
        if hasattr(self, "_draft_timer"):
            self._draft_timer.start()

    def _persist_draft(self):
        if self.cart:
            save_sales_draft(self.cart, self.selected_customer)
        else:
            clear_sales_draft()

    def _offer_draft_restore(self):
        draft = load_sales_draft()
        if not draft:
            return
        reason = "Phần mềm có thể đã bị tắt đột ngột. " if previous_run_was_unclean() else ""
        answer = QMessageBox.question(
            self,
            "Khôi phục phiên bán hàng",
            reason + "Đã tìm thấy giỏ hàng chưa thanh toán. Bạn có muốn khôi phục không?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if answer != QMessageBox.Yes:
            clear_sales_draft()
            return
        products_by_id = {int(p["id"]): p for p in search_products("", limit=100000)}
        restored = []
        skipped = 0
        for raw in draft.get("cart", []):
            product = products_by_id.get(int(raw.get("product_id", 0) or 0))
            if not product:
                skipped += 1
                continue
            item = dict(raw)
            item["product_data"] = product
            item["units"] = product_units(product)
            item["quantity"] = max(1, int(item.get("quantity", 1) or 1))
            item["stock_ratio"] = float(item.get("stock_ratio", 1) or 1)
            available = self._available_stock_for_unit(product, item["stock_ratio"])
            if available <= 0:
                skipped += 1
                continue
            item["quantity"] = min(item["quantity"], available)
            item["unit_price"] = float(item.get("unit_price", 0) or 0)
            item["subtotal"] = item["quantity"] * item["unit_price"]
            restored.append(item)
        self.cart = restored
        self.selected_customer = draft.get("customer") if isinstance(draft.get("customer"), dict) else None
        if self.selected_customer:
            self.customer_label.setText(f"Khách: {self.selected_customer.get('name','')}")
            self.customer_search.setText(self.selected_customer.get("name", ""))
        self.render_cart()
        if skipped:
            QMessageBox.information(self, "Khôi phục phiên", f"Đã khôi phục giỏ hàng; bỏ qua {skipped} sản phẩm không còn hợp lệ hoặc hết tồn.")

    def _build(self):
        self.setStyleSheet("""
            QWidget { background:#F4F7FB; color:#0F172A; }
            QLabel { background:transparent; border:none; }
            QLabel#pageTitle { font-size:24px; font-weight:900; color:#0F172A; }
            QLabel#pageSub { color:#64748B; font-size:13px; }
            QFrame#searchPanel, QFrame#cartPanel, QFrame#summaryStrip {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:16px;
            }
            QLabel#sectionTitle { color:#0F172A; font-size:17px; font-weight:900; }
            QLabel#muted { color:#64748B; font-weight:700; }
            QLineEdit {
                background:#FFFFFF; color:#0F172A;
                border:1px solid #CBD5E1; border-radius:11px;
                padding:10px 12px; min-height:34px; font-size:14px;
            }
            QLineEdit:focus { border:1px solid #2563EB; }
            QListWidget {
                background:#FFFFFF; border:1px solid #E2E8F0;
                border-radius:10px; color:#0F172A;
            }
            QPushButton { border:none; border-radius:10px; padding:9px 13px; font-weight:900; }
            QPushButton#pay { background:#2563EB; color:white; font-size:16px; min-height:46px; }
            QPushButton#pay:hover { background:#1D4ED8; }
            QPushButton#danger { background:#FEE2E2; color:#B91C1C; border:1px solid #FECACA; }
            QPushButton#secondary { background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1; }
            QTableWidget {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px;
                gridline-color:#EEF2F7; selection-background-color:#DBEAFE; selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#F8FAFC; color:#475569; padding:9px; border:none; font-weight:900;
            }
            QComboBox, QSpinBox {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:8px; padding:5px; min-height:28px;
            }
        """)
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(13)

        search_panel = QFrame()
        search_panel.setObjectName("searchPanel")
        search_lay = QHBoxLayout(search_panel)
        search_lay.setContentsMargins(14, 12, 14, 12)
        search_lay.setSpacing(10)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm sản phẩm theo tên, SKU...")
        self.search.textChanged.connect(self.load_products)
        self.barcode = QLineEdit()
        self.barcode.setPlaceholderText("Quét mã vạch liên tục (tự nhận)")
        self.barcode.returnPressed.connect(self.scan_barcode)
        self.barcode.setMaximumWidth(280)
        self.barcode_timer = QTimer(self)
        self.barcode_timer.setSingleShot(True)
        self.barcode_timer.setInterval(180)
        self.barcode_timer.timeout.connect(self.scan_barcode_auto)
        self.barcode.textEdited.connect(self.schedule_barcode_scan)
        search_lay.addWidget(self.search, 1)
        search_lay.addWidget(self.barcode)
        left.addWidget(search_panel)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border:none; background:transparent; }")
        self.product_container = QWidget()
        self.product_container.setStyleSheet("background:transparent;")
        self.grid = QGridLayout(self.product_container)
        self.grid.setSpacing(13)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.scroll.setWidget(self.product_container)
        left.addWidget(self.scroll, 1)

        root.addLayout(left, 1)

        right = QFrame()
        right.setObjectName("cartPanel")
        right.setMinimumWidth(410)
        right.setMaximumWidth(470)
        r = QVBoxLayout(right)
        r.setContentsMargins(16, 16, 16, 16)
        r.setSpacing(11)

        cart_head = QHBoxLayout()
        cart_title = QLabel("Giỏ hàng")
        cart_title.setObjectName("sectionTitle")
        self.item_count = QLabel("0 sản phẩm")
        self.item_count.setObjectName("muted")
        cart_head.addWidget(cart_title)
        cart_head.addStretch()
        cart_head.addWidget(self.item_count)
        r.addLayout(cart_head)

        self.customer_search = QLineEdit()
        self.customer_search.setPlaceholderText("Tìm khách quen theo tên/SĐT...")
        self.customer_search.textChanged.connect(self.search_customer)
        customer_row = QHBoxLayout()
        customer_row.addWidget(self.customer_search, 1)
        add_customer_btn = QPushButton("+ Khách mới")
        add_customer_btn.setObjectName("secondary")
        add_customer_btn.clicked.connect(self.quick_add_customer)
        customer_row.addWidget(add_customer_btn)
        r.addLayout(customer_row)

        self.customer_list = QListWidget()
        self.customer_list.setMaximumHeight(82)
        self.customer_list.itemClicked.connect(self.pick_customer)
        r.addWidget(self.customer_list)

        self.customer_label = QLabel("Khách: Khách lẻ")
        self.customer_label.setStyleSheet("color:#1D4ED8;font-weight:900;background:#EFF6FF;border-radius:10px;padding:8px 10px;")
        r.addWidget(self.customer_label)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Sản phẩm", "ĐVT", "SL", "Đơn giá", "Tiền", ""])
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 6):
            header.setSectionResizeMode(col, QHeaderView.Fixed)
        self.table.setColumnWidth(1, 80)
        self.table.setColumnWidth(2, 92)
        self.table.setColumnWidth(3, 105)
        self.table.setColumnWidth(4, 110)
        self.table.setColumnWidth(5, 58)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(58)
        self.table.verticalHeader().setMinimumSectionSize(58)
        r.addWidget(self.table, 1)

        summary = QFrame()
        summary.setObjectName("summaryStrip")
        sum_lay = QVBoxLayout(summary)
        sum_lay.setContentsMargins(14, 12, 14, 12)
        sum_lay.setSpacing(4)
        total_caption = QLabel("TỔNG THANH TOÁN")
        total_caption.setObjectName("totalCaption")
        total_caption.setAttribute(Qt.WA_StyledBackground, False)
        total_caption.setAutoFillBackground(False)
        total_caption.setStyleSheet(
            "background:transparent;border:none;color:#64748B;"
            "font-weight:900;font-size:11px;padding:0;"
        )
        self.total_label = QLabel("0 đ")
        self.total_label.setObjectName("totalValue")
        self.total_label.setAttribute(Qt.WA_StyledBackground, False)
        self.total_label.setAutoFillBackground(False)
        self.total_label.setStyleSheet(
            "background:transparent;border:none;font-size:32px;"
            "color:#2563EB;font-weight:900;padding:0;"
        )
        sum_lay.addWidget(total_caption)
        sum_lay.addWidget(self.total_label)
        r.addWidget(summary)

        actions = QHBoxLayout()
        clear_btn = QPushButton("Xóa giỏ")
        clear_btn.setObjectName("danger")
        clear_btn.clicked.connect(self.clear_cart)
        pay = QPushButton("THANH TOÁN")
        pay.setObjectName("pay")
        pay.setMinimumHeight(52)
        pay.setStyleSheet("""
            QPushButton {
                background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8;
                border-radius:10px; font-size:16px; font-weight:900;
                padding:10px 18px;
            }
            QPushButton:hover { background:#1D4ED8; }
            QPushButton:pressed { background:#1E40AF; }
            QPushButton:disabled {
                background:#E2E8F0; color:#64748B; border-color:#CBD5E1;
            }
        """)
        pay.clicked.connect(self.do_checkout)
        actions.addWidget(clear_btn)
        actions.addWidget(pay, 1)
        r.addLayout(actions)

        hold_actions = QHBoxLayout()
        hold_btn = QPushButton("GIỮ ĐƠN  F4")
        hold_btn.setObjectName("secondary")
        hold_btn.clicked.connect(self.hold_current_order)
        open_hold_btn = QPushButton("ĐƠN ĐANG GIỮ")
        open_hold_btn.setObjectName("secondary")
        open_hold_btn.clicked.connect(self.open_held_orders)
        hold_actions.addWidget(hold_btn)
        hold_actions.addWidget(open_hold_btn)
        r.addLayout(hold_actions)

        hint = QLabel("F2: quét mã  •  F4: giữ đơn  •  F5: làm mới  •  F8: thanh toán  •  Esc: xóa ô tìm")
        hint.setObjectName("shortcutHint")
        hint.setWordWrap(True)
        hint.setAttribute(Qt.WA_StyledBackground, False)
        hint.setAutoFillBackground(False)
        hint.setStyleSheet(
            "background:transparent;border:none;color:#64748B;"
            "font-size:11px;font-weight:700;padding:0;"
        )
        r.addWidget(hint)

        root.addWidget(right)

    def _install_shortcuts(self):
        QShortcut(QKeySequence("F2"), self, activated=lambda: self.barcode.setFocus())
        QShortcut(QKeySequence("F4"), self, activated=self.hold_current_order)
        QShortcut(QKeySequence("F5"), self, activated=self.refresh_pos)
        QShortcut(QKeySequence("F8"), self, activated=self.do_checkout)
        QShortcut(QKeySequence("Esc"), self, activated=self.clear_search_fields)

    def clear_search_fields(self):
        target = self.focusWidget()
        if target in (self.search, self.barcode, self.customer_search):
            target.clear()
        else:
            self.search.clear()
            self.barcode.clear()

    def _load_held_orders(self):
        try:
            if self.held_orders_file.exists():
                data = json.loads(self.held_orders_file.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    def _save_held_orders(self, orders):
        ensure_app_dirs()
        tmp = self.held_orders_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(orders, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.held_orders_file)

    def hold_current_order(self):
        if not self.cart:
            QMessageBox.information(self, "Giữ đơn", "Giỏ hàng đang trống.")
            return
        default_name = f"Đơn {datetime.now().strftime('%H:%M %d/%m')}"
        name, ok = QInputDialog.getText(self, "Giữ đơn", "Tên ghi nhớ:", text=default_name)
        if not ok:
            return
        serial_cart = []
        for item in self.cart:
            clean = {k: v for k, v in item.items() if k not in ("product_data", "units")}
            clean["product_id"] = int(clean["product_id"])
            serial_cart.append(clean)
        orders = self._load_held_orders()
        orders.append({
            "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
            "name": name.strip() or default_name,
            "created_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "customer": self.selected_customer,
            "cart": serial_cart,
        })
        self._save_held_orders(orders)
        self.cart = []
        self.selected_customer = None
        self.customer_search.clear()
        self.customer_label.setText("Khách: Khách lẻ")
        self.render_cart()
        QMessageBox.information(self, "Giữ đơn", "Đã lưu đơn đang giữ. Bạn có thể tiếp tục bán cho khách khác.")

    def open_held_orders(self):
        orders = self._load_held_orders()
        if not orders:
            QMessageBox.information(self, "Đơn đang giữ", "Chưa có đơn nào đang giữ.")
            return
        dialog = HeldOrdersDialog(orders, self)
        result = dialog.exec()
        remaining = dialog.remaining_orders()
        if result == QDialog.Accepted and dialog.selected_order:
            selected_id = dialog.selected_order.get("id")
            remaining = [o for o in remaining if o.get("id") != selected_id]
            if self.cart and QMessageBox.question(self, "Khôi phục đơn", "Giỏ hiện tại sẽ được giữ tự động trước khi mở đơn khác. Tiếp tục?") != QMessageBox.Yes:
                return
            if self.cart:
                serial_cart = []
                for current in self.cart:
                    clean = {k: v for k, v in current.items() if k not in ("product_data", "units")}
                    clean["product_id"] = int(clean["product_id"])
                    serial_cart.append(clean)
                remaining.append({
                    "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
                    "name": f"Tự giữ {datetime.now().strftime('%H:%M %d/%m')}",
                    "created_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "customer": self.selected_customer,
                    "cart": serial_cart,
                })
            restored = []
            products_by_id = {int(p["id"]): p for p in search_products("", limit=100000)}
            for item in dialog.selected_order.get("cart", []):
                product = products_by_id.get(int(item.get("product_id", 0)))
                if not product:
                    continue
                item["product_data"] = product
                item["units"] = product_units(product)
                restored.append(item)
            self.cart = restored
            self.selected_customer = dialog.selected_order.get("customer")
            if self.selected_customer:
                self.customer_label.setText(f"Khách: {self.selected_customer.get('name','')} • {self.selected_customer.get('member_tier','Đồng')} • {float(self.selected_customer.get('points',0)):g} điểm")
            else:
                self.customer_label.setText("Khách: Khách lẻ")
            self.render_cart()
        self._save_held_orders(remaining)

    def clear_products(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _grid_columns(self):
        width = max(1, self.scroll.viewport().width())
        if width >= 1050:
            return 4
        if width >= 760:
            return 3
        return 2

    def load_products(self):
        keyword = self.search.text().strip()
        self.clear_products()
        self.products = search_products(keyword, limit=80)
        if not self.products:
            text = "Không tìm thấy sản phẩm" if keyword else "Chưa có sản phẩm đang bán. Hãy thêm sản phẩm ở mục Sản phẩm."
            empty = QLabel(text)
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("font-size:18px; color:#64748B;")
            self.grid.addWidget(empty, 0, 0)
            return
        cols = self._grid_columns()
        for i, p in enumerate(self.products):
            self.grid.addWidget(ProductCard(p, self.add_to_cart), i // cols, i % cols)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.products:
            self.load_products()

    def refresh_pos(self):
        self.search.clear()
        self.load_products()
        self.barcode.clear()
        self.barcode.setFocus()

    def schedule_barcode_scan(self, text):
        value = str(text or "").strip()
        if len(value) >= 4:
            self.barcode_timer.start()

    def scan_barcode_auto(self):
        code = self.barcode.text().strip()
        if len(code) < 4:
            return
        product = find_product_by_barcode(code)
        if product:
            self.add_scanned_product(product)
            self.barcode.clear()
            self.barcode.setFocus()

    def add_scanned_product(self, product):
        ratio = float(product.get("barcode_ratio", 1) or 1)
        unit_name = str(product.get("barcode_unit") or product.get("unit") or "cái")
        if abs(ratio - 1.0) < 1e-9:
            self.add_to_cart(product)
            return
        units = product_units(product)
        matched = next((u for u in units if abs(float(u.get("ratio",1))-ratio)<1e-9), None)
        if not matched:
            base_price = float(product.get("selling_price",0) or 0)
            matched = {"name": unit_name, "ratio": ratio, "price": base_price * ratio}
            units.append(matched)
        stock=float(product.get("stock",0) or 0)
        if self._cart_real_qty_for_product(product["id"])+ratio > stock:
            QMessageBox.warning(self,"Không đủ tồn",f"Không đủ tồn để bán 1 {unit_name}.")
            return
        for item in self.cart:
            if item["product_id"]==product["id"] and item.get("sale_unit")==matched["name"]:
                item["quantity"]+=1; item["subtotal"]=item["quantity"]*item["unit_price"]
                self.render_cart(); return
        self.cart.append({
            "product_id":product["id"], "product_name":product["name"],
            "product_data":product, "units":units, "quantity":1,
            "sale_unit":matched["name"], "stock_ratio":matched["ratio"],
            "unit_price":matched["price"],
            "cost_price":float(product.get("cost_price",0) or 0),
            "subtotal":matched["price"],
        })
        self.render_cart()

    def quick_add_customer(self):
        from services.customer_service import create_customer, get_customer

        # Dùng một QDialog riêng thay cho hai QInputDialog hệ thống liên tiếp.
        # Cách này tránh hiện tượng chớp/nháy cửa sổ trên Windows khi DPI cao
        # hoặc khi ứng dụng đang dùng stylesheet toàn cục.
        dialog = QDialog(self)
        dialog.setWindowTitle("Thêm khách nhanh")
        dialog.setModal(True)
        dialog.setMinimumWidth(420)
        dialog.setAttribute(Qt.WA_DeleteOnClose, False)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        title = QLabel("Thông tin khách hàng")
        title.setStyleSheet("font-size:18px;font-weight:800;color:#0F172A;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)

        name_input = QLineEdit(dialog)
        name_input.setPlaceholderText("Nhập tên khách hàng")
        name_input.setMinimumHeight(40)
        name_input.setClearButtonEnabled(True)

        phone_input = QLineEdit(dialog)
        phone_input.setPlaceholderText("Nhập số điện thoại (không bắt buộc)")
        phone_input.setMinimumHeight(40)
        phone_input.setClearButtonEnabled(True)

        form.addRow("Tên khách hàng *", name_input)
        form.addRow("Số điện thoại", phone_input)
        layout.addLayout(form)

        error_label = QLabel("")
        error_label.setStyleSheet("color:#DC2626;font-weight:600;")
        error_label.setWordWrap(True)
        error_label.hide()
        layout.addWidget(error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel,
            parent=dialog,
        )
        buttons.button(QDialogButtonBox.Save).setText("Lưu khách hàng")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.button(QDialogButtonBox.Save).setMinimumHeight(40)
        buttons.button(QDialogButtonBox.Cancel).setMinimumHeight(40)
        layout.addWidget(buttons)

        def accept_dialog():
            if not name_input.text().strip():
                error_label.setText("Vui lòng nhập tên khách hàng.")
                error_label.show()
                name_input.setFocus()
                return
            dialog.accept()

        buttons.accepted.connect(accept_dialog)
        buttons.rejected.connect(dialog.reject)
        apply_dialog_readability(dialog)
        name_input.setFocus()

        if dialog.exec() != QDialog.Accepted:
            return

        try:
            customer_id = create_customer(
                name_input.text().strip(),
                phone_input.text().strip(),
            )
            self.selected_customer = get_customer(customer_id)
            self.customer_label.setText(
                f"Khách: {self.selected_customer.get('name','')} • "
                f"{self.selected_customer.get('member_tier','Đồng')} • "
                f"{float(self.selected_customer.get('points',0)):g} điểm"
            )
            self.customer_search.setText(self.selected_customer.get("name", ""))
        except Exception as exc:
            QMessageBox.critical(self, "Không thêm được khách", str(exc))

    def scan_barcode(self):
        code = self.barcode.text().strip()
        if not code:
            return
        product = find_product_by_barcode(code)
        if product:
            self.add_scanned_product(product)
            self.barcode.clear()
            self.barcode.setFocus()
        else:
            QMessageBox.warning(self, "Không tìm thấy", "Không có mã vạch này")
            self.barcode.selectAll()

    def search_customer(self):
        self.customer_list.clear()
        keyword = self.customer_search.text().strip()
        if not keyword:
            return
        for c in find_customer(keyword)[:8]:
            item = QListWidgetItem(f"{c.get('name','')} | {c.get('phone','')} | ⭐{c.get('points',0)}")
            item.setData(Qt.UserRole, c)
            self.customer_list.addItem(item)

    def pick_customer(self, item):
        self.selected_customer = item.data(Qt.UserRole)
        self.customer_label.setText(f"Khách: {self.selected_customer.get('name','')} • {self.selected_customer.get('member_tier','Đồng')} • {float(self.selected_customer.get('points',0)):g} điểm")
        self.customer_search.setText(self.selected_customer.get("name", ""))
        self.customer_list.clear()

    def _available_stock_for_unit(self, product, ratio):
        try:
            stock = float(product.get("stock", 0) or 0)
            ratio = float(ratio or 1)
            if ratio <= 0:
                ratio = 1
            return int(stock // ratio)
        except Exception:
            return 0

    def _cart_real_qty_for_product(self, product_id):
        total = 0.0
        for item in self.cart:
            if item.get("product_id") == product_id:
                total += float(item.get("quantity", 0) or 0) * float(item.get("stock_ratio", 1) or 1)
        return total

    def add_to_cart(self, product):
        units = product_units(product)
        default = units[0]
        stock = float(product.get("stock", 0) or 0)
        if stock <= 0:
            QMessageBox.warning(self, "Hết hàng", f"{product.get('name','Sản phẩm')} hiện không còn tồn kho.")
            return
        if self._cart_real_qty_for_product(product["id"]) + float(default.get("ratio", 1) or 1) > stock:
            QMessageBox.warning(self, "Không đủ tồn", f"Không thể thêm quá số tồn hiện có: {qty_text(stock)} {product.get('unit','')}.")
            return
        for item in self.cart:
            if item["product_id"] == product["id"] and item.get("sale_unit") == default["name"]:
                item["quantity"] += 1
                item["subtotal"] = item["quantity"] * item["unit_price"]
                self.render_cart()
                return
        self.cart.append({
            "product_id": product["id"],
            "product_name": product["name"],
            "product_data": product,
            "units": units,
            "quantity": 1,
            "sale_unit": default["name"],
            "stock_ratio": default["ratio"],
            "unit_price": default["price"],
            "cost_price": float(product.get("cost_price", 0) or 0),
            "subtotal": default["price"],
        })
        self.render_cart()

    def render_cart(self):
        self.table.setRowCount(0)
        total = 0
        total_qty = 0
        for index, item in enumerate(self.cart):
            row = self.table.rowCount()
            self.table.insertRow(row)
            total += item["subtotal"]
            total_qty += item["quantity"]

            self._set_cell(row, 0, item["product_name"])

            unit_box = QComboBox()
            for u in item.get("units", []):
                unit_box.addItem(u["name"], u)
            unit_box.setCurrentText(item.get("sale_unit", ""))
            unit_box.currentIndexChanged.connect(lambda _, i=index, box=unit_box: self.change_unit(i, box.currentData()))
            self.table.setCellWidget(row, 1, unit_box)

            qty = QSpinBox()
            qty.setMinimum(1)
            qty.setMaximum(max(1, self._available_stock_for_unit(item.get("product_data", {}), item.get("stock_ratio", 1))))
            qty.setValue(min(int(item["quantity"]), qty.maximum()))
            qty.valueChanged.connect(lambda value, i=index: self.change_qty(i, value))
            self.table.setCellWidget(row, 2, qty)

            self._set_cell(row, 3, fmt(item["unit_price"]))
            self._set_cell(row, 4, fmt(item["subtotal"]))

            del_btn = QPushButton("×")
            del_btn.setObjectName("danger")
            del_btn.setFixedWidth(34)
            del_btn.clicked.connect(lambda _, i=index: self.remove_item(i))
            self.table.setCellWidget(row, 5, del_btn)

        self.total_label.setText(fmt(total))
        self.item_count.setText(f"{len(self.cart)} dòng • {qty_text(total_qty)} SP")
        self._schedule_draft_save()

    def _set_cell(self, row, col, text):
        cell = QTableWidgetItem(str(text))
        cell.setFlags(cell.flags() & ~Qt.ItemIsEditable)
        if col in (3, 4):
            cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table.setItem(row, col, cell)

    def change_unit(self, index, unit):
        if index >= len(self.cart) or not unit:
            return
        item = self.cart[index]
        item["sale_unit"] = unit["name"]
        item["stock_ratio"] = unit["ratio"]
        item["unit_price"] = unit["price"]
        max_qty = self._available_stock_for_unit(item.get("product_data", {}), item.get("stock_ratio", 1))
        if max_qty <= 0:
            QMessageBox.warning(self, "Không đủ tồn", "Đơn vị này lớn hơn số tồn hiện có.")
            item["quantity"] = 1
        elif item["quantity"] > max_qty:
            item["quantity"] = max_qty
            QMessageBox.information(self, "Đã tự chỉnh số lượng", f"Số lượng tối đa cho đơn vị này là {max_qty}.")
        item["subtotal"] = item["quantity"] * item["unit_price"]
        self.render_cart()

    def change_qty(self, index, value):
        if index >= len(self.cart):
            return
        item = self.cart[index]
        max_qty = self._available_stock_for_unit(item.get("product_data", {}), item.get("stock_ratio", 1))
        if value > max_qty:
            value = max_qty
            QMessageBox.warning(self, "Không đủ tồn", f"Số lượng tối đa có thể bán là {max_qty}.")
        item["quantity"] = value
        item["subtotal"] = item["quantity"] * item["unit_price"]
        self.render_cart()

    def remove_item(self, index):
        if index < len(self.cart):
            self.cart.pop(index)
            self.render_cart()

    def clear_cart(self):
        if not self.cart:
            return
        if QMessageBox.question(self, "Xác nhận", "Xóa toàn bộ giỏ hàng?") == QMessageBox.Yes:
            self.cart = []
            self.render_cart()

    def do_checkout(self):
        if not self.cart:
            QMessageBox.warning(self, "Thông báo", "Giỏ hàng trống")
            return
        total = sum(i["subtotal"] for i in self.cart)
        cost = sum(i["cost_price"] * i["quantity"] * float(i.get("stock_ratio", 1) or 1) for i in self.cart)
        dialog = CheckoutDialog(total, self.selected_customer, self)
        if dialog.exec() != QDialog.Accepted:
            return
        data = dialog.result_data or {}
        debt_amount = sum(
            float(item.get("amount") or 0)
            for item in data.get("payment_splits", [])
            if item.get("method") == "debt"
        )
        if debt_amount > 0 and not self.selected_customer:
            QMessageBox.warning(self, "Thiếu khách hàng", "Có phần công nợ nên cần chọn khách hàng.")
            return
        try:
            invoice_no, invoice = create_invoice(
                self.cart,
                data.get("total", total),
                cost,
                payment_method=data.get("payment_method", "cash"),
                customer=self.selected_customer,
                note=data.get("note", ""),
                original_amount=data.get("original_amount", total),
                discount_amount=data.get("discount_amount", 0),
                paid_amount=data.get("paid_amount", 0),
                change_amount=data.get("change_amount", 0),
                payment_splits=data.get("payment_splits", []),
            )

            if invoice:
                try:
                    log_activity("Tạo hóa đơn", f"{invoice.get('invoice_number','')} - {fmt(invoice.get('total_amount', 0))}")
                except Exception:
                    pass

                success = PaymentSuccessDialog(invoice, self)
                success.exec()
                if success.should_print:
                    try:
                        print_invoice(invoice, invoice_items(invoice["id"]))
                        QMessageBox.information(self, "In hóa đơn", "Đã gửi lệnh in hóa đơn.")
                    except Exception as print_error:
                        QMessageBox.warning(self, "Lỗi in hóa đơn", str(print_error))
            else:
                QMessageBox.information(self, "Thành công", f"Đã tạo hóa đơn {invoice_no}")

            self.cart = []
            self.selected_customer = None
            clear_sales_draft()
            self.customer_label.setText("Khách: Khách lẻ")
            self.customer_search.clear()
            self.render_cart()
            self.load_products()
            self.sale_completed.emit()
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", str(e))
