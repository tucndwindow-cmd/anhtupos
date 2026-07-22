from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QFormLayout,
    QDialogButtonBox, QMessageBox, QTextEdit, QFrame
)

from services.cash_session_service import (
    active_session, open_session, close_session, list_sessions,
    shift_report_summary, get_session
)
from ui.ui_polish import apply_dialog_readability


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


class OpenShiftDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.setWindowTitle("Mở ca bán hàng")
        self.resize(460, 280)
        self.setStyleSheet("QDialog{background:#F8FAFC;color:#0F172A;} QLabel{color:#0F172A;font-size:14px;font-weight:700;} QLineEdit,QTextEdit{background:#FFFFFF;color:#0F172A;border:1px solid #94A3B8;border-radius:8px;padding:8px;font-size:14px;} QLineEdit::placeholder{color:#64748B;} QTextEdit::placeholder{color:#64748B;} QPushButton{color:#0F172A;padding:8px 14px;font-weight:800;}")
        lay = QVBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)
        self.opening = QLineEdit("0")
        self.note = QTextEdit()
        self.note.setFixedHeight(70)
        form.addRow("Tiền mặt đầu ca", self.opening)
        form.addRow("Ghi chú mở ca", self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Mở ca")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        apply_dialog_readability(self)

    def data(self):
        return float((self.opening.text() or "0").replace(",", "").replace("đ", "").strip() or 0), self.note.toPlainText()


class CloseShiftDialog(QDialog):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.session = session
        self.summary = shift_report_summary(session)
        self.setWindowTitle("Đóng ca bán hàng")
        self.resize(520, 420)
        self.setStyleSheet("QDialog{background:#F8FAFC;color:#0F172A;} QLabel{color:#0F172A;font-size:14px;font-weight:700;} QLabel#big{font-size:18px;font-weight:900;color:#1D4ED8;} QLineEdit,QTextEdit{background:#FFFFFF;color:#0F172A;border:1px solid #94A3B8;border-radius:8px;padding:8px;font-size:14px;} QLineEdit::placeholder{color:#64748B;} QTextEdit::placeholder{color:#64748B;} QPushButton{color:#0F172A;padding:8px 14px;font-weight:800;}")
        lay = QVBoxLayout(self)
        info = QLabel(
            f"Ca: {session.get('session_number')} | Mở lúc: {session.get('opened_at')}\n"
            f"Tiền đầu ca: {money(session.get('opening_cash'))}\n"
            f"Tiền mặt bán trong ca: {money(self.summary.get('cash_sales'))}\n"
            f"Chuyển khoản/thẻ: {money(self.summary.get('transfer_sales',0)+self.summary.get('card_sales',0))}\n"
            f"Doanh thu ca: {money(self.summary.get('total_sales'))} | Hóa đơn: {self.summary.get('invoice_count')}\n"
            f"Tiền mặt dự kiến cuối ca: {money(self.summary.get('expected_cash'))}"
        )
        info.setObjectName("big")
        lay.addWidget(info)
        form = QFormLayout()
        lay.addLayout(form)
        self.closing = QLineEdit(str(int(self.summary.get("expected_cash", 0))))
        self.note = QTextEdit()
        self.note.setFixedHeight(80)
        form.addRow("Tiền mặt thực tế bàn giao", self.closing)
        form.addRow("Ghi chú đóng ca", self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Đóng ca")
        buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        apply_dialog_readability(self)

    def data(self):
        return float((self.closing.text() or "0").replace(",", "").replace("đ", "").strip() or 0), self.note.toPlainText()


class Card(QFrame):
    def __init__(self, title, value):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        self.value = QLabel(value)
        self.value.setObjectName("cardValue")
        lay.addWidget(t)
        lay.addWidget(self.value)


class ShiftsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.sessions = []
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
        self.refresh_all()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(14)

        header = QHBoxLayout()
        header.addStretch()

        self.open_btn = QPushButton("▶ Mở ca")
        self.open_btn.setObjectName("success")
        self.open_btn.clicked.connect(self.open_shift)
        header.addWidget(self.open_btn)

        self.close_btn = QPushButton("■ Đóng ca")
        self.close_btn.setObjectName("danger")
        self.close_btn.clicked.connect(self.close_shift)
        header.addWidget(self.close_btn)

        refresh = QPushButton("Làm mới")
        refresh.setObjectName("secondary")
        refresh.clicked.connect(self.refresh_all)
        header.addWidget(refresh)
        lay.addLayout(header)

        cards = QHBoxLayout()
        self.card_status = Card("Trạng thái", "-")
        self.card_total = Card("Doanh thu ca", "0 đ")
        self.card_cash = Card("Tiền mặt dự kiến", "0 đ")
        self.card_diff = Card("Lệch quỹ", "0 đ")
        for c in [self.card_status, self.card_total, self.card_cash, self.card_diff]:
            cards.addWidget(c)
        lay.addLayout(cards)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels([
            "Mã ca", "Nhân viên", "Mở ca", "Đóng ca", "Trạng thái",
            "HĐ", "Doanh thu", "Tiền mặt", "Tiền dự kiến", "Lệch"
        ])
        header = self.table.horizontalHeader()
        header.setMinimumHeight(44)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        for col in range(5, 10):
            header.setSectionResizeMode(col, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 165)
        self.table.setColumnWidth(3, 165)
        self.table.setColumnWidth(4, 110)
        self.table.setColumnWidth(5, 60)
        self.table.setColumnWidth(6, 120)
        self.table.setColumnWidth(7, 120)
        self.table.setColumnWidth(8, 130)
        self.table.setColumnWidth(9, 110)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.verticalHeader().setMinimumSectionSize(54)
        lay.addWidget(self.table, 1)

    def refresh_all(self):
        current = active_session()
        if current:
            summary = shift_report_summary(current)
            self.card_status.value.setText(f"Đang mở: {current.get('session_number')}")
            self.card_total.value.setText(money(summary.get("total_sales")))
            self.card_cash.value.setText(money(summary.get("expected_cash")))
            self.card_diff.value.setText("Chưa đóng")
            self.open_btn.setEnabled(False)
            self.close_btn.setEnabled(True)
        else:
            self.card_status.value.setText("Chưa mở ca")
            self.card_total.value.setText("0 đ")
            self.card_cash.value.setText("0 đ")
            self.card_diff.value.setText("0 đ")
            self.open_btn.setEnabled(True)
            self.close_btn.setEnabled(False)

        self.sessions = list_sessions()
        self.table.setRowCount(0)
        for r, s in enumerate(self.sessions):
            self.table.insertRow(r)
            vals = [
                s.get("session_number",""), s.get("username",""), s.get("opened_at",""),
                s.get("closed_at",""), "Đang mở" if s.get("status")=="open" else "Đã đóng",
                s.get("invoice_count",0), money(s.get("total_sales",0)), money(s.get("cash_sales",0)),
                money(s.get("expected_cash",0)), money(s.get("difference",0)),
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(str(v or ""))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if c >= 5:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)

    def open_shift(self):
        d = OpenShiftDialog(self)
        if d.exec() == QDialog.Accepted:
            try:
                opening, note = d.data()
                no = open_session(opening, note)
                self.refresh_all()
                QMessageBox.information(self, "Đã mở ca", f"Đã mở ca {no}.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi mở ca", str(exc))

    def close_shift(self):
        session = active_session()
        if not session:
            QMessageBox.warning(self, "Chưa mở ca", "Không có ca đang mở.")
            return
        d = CloseShiftDialog(session, self)
        if d.exec() == QDialog.Accepted:
            try:
                closing, note = d.data()
                closed = close_session(session["id"], closing, note)
                self.refresh_all()
                diff = float(closed.get("difference") or 0)
                QMessageBox.information(self, "Đã đóng ca", f"Đã đóng ca.\nLệch quỹ: {money(diff)}")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi đóng ca", str(exc))
