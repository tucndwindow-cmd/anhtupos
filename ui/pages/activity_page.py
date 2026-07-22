import json

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog,
    QHeaderView, QDateEdit, QFrame, QDialog, QTextEdit, QDialogButtonBox,
    QAbstractItemView,
)

from services.activity_service import (
    read_audit_logs, audit_users, audit_categories, clear_activity_logs,
    export_activity_logs, export_activity_logs_excel, log_activity,
)
from services.auth_service import has_permission


def _pretty_json(value):
    if value in (None, ""):
        return "Không có dữ liệu"
    try:
        parsed = json.loads(value) if isinstance(value, str) else value
        return json.dumps(parsed, ensure_ascii=False, indent=2, default=str)
    except Exception:
        return str(value)


class AuditDetailDialog(QDialog):
    def __init__(self, row, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chi tiết nhật ký hoạt động")
        self.resize(820, 620)
        self.setMinimumSize(700, 520)
        self.setStyleSheet("""
            QDialog { background:#F5F7FB; color:#0F172A; }
            QLabel#title { font-size:20px; font-weight:900; color:#0F172A; }
            QLabel#meta { color:#526176; font-size:12px; font-weight:700; }
            QFrame#card {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px;
            }
            QTextEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:8px; font-family:Consolas;
            }
            QPushButton {
                min-height:38px; border-radius:9px; padding:8px 18px;
                font-weight:900;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel(str(row.get("action") or "Nhật ký hoạt động"))
        title.setObjectName("title")
        status = "Thành công" if int(row.get("success", 1) or 0) else "Thất bại"
        meta = QLabel(
            f"{row.get('created_at','')} • {row.get('username') or 'system'} "
            f"• {row.get('role','')} • {row.get('category','')} • {status}"
        )
        meta.setObjectName("meta")
        meta.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(meta)

        detail_card = QFrame()
        detail_card.setObjectName("card")
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(14, 12, 14, 12)
        detail_layout.addWidget(QLabel(
            f"Đối tượng: {row.get('entity_type','')} #{row.get('entity_id','')}".strip()
        ))
        detail = QLabel(str(row.get("detail") or "Không có mô tả"))
        detail.setWordWrap(True)
        detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        detail_layout.addWidget(detail)
        layout.addWidget(detail_card)

        data_row = QHBoxLayout()
        before_box = QVBoxLayout()
        before_box.addWidget(QLabel("Dữ liệu trước"))
        before_text = QTextEdit()
        before_text.setReadOnly(True)
        before_text.setPlainText(_pretty_json(row.get("before_data")))
        before_box.addWidget(before_text)

        after_box = QVBoxLayout()
        after_box.addWidget(QLabel("Dữ liệu sau"))
        after_text = QTextEdit()
        after_text.setReadOnly(True)
        after_text.setPlainText(_pretty_json(row.get("after_data")))
        after_box.addWidget(after_text)

        data_row.addLayout(before_box, 1)
        data_row.addLayout(after_box, 1)
        layout.addLayout(data_row, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Đóng")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class ActivityPage(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.setObjectName("activityPage")
        self.setStyleSheet("""
            QWidget#activityPage { background:#F5F7FB; color:#0F172A; }
            QFrame#filterCard, QFrame#tableCard {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLineEdit, QComboBox, QDateEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:7px 9px; min-height:34px;
            }
            QPushButton {
                min-height:38px; border-radius:9px; padding:8px 13px;
                font-size:12px; font-weight:900;
            }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8; }
            QPushButton#secondary { background:#FFFFFF; color:#334155; border:1px solid #CBD5E1; }
            QPushButton#success { background:#059669; color:#FFFFFF; border:1px solid #047857; }
            QPushButton#danger { background:#FFF1F2; color:#BE123C; border:1px solid #FECDD3; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A; border:none;
                alternate-background-color:#F8FAFC; gridline-color:#E2E8F0;
                selection-background-color:#DBEAFE; selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#EFF6FF; color:#334155; padding:10px 7px;
                border:none; border-bottom:1px solid #CBD5E1; font-weight:900;
            }
            QLabel#summary { color:#526176; font-size:12px; font-weight:800; }
        """)
        self._build()
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        filter_card = QFrame()
        filter_card.setObjectName("filterCard")
        filters = QVBoxLayout(filter_card)
        filters.setContentsMargins(14, 12, 14, 12)
        filters.setSpacing(9)

        row1 = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Tìm thao tác, chi tiết, mã chứng từ hoặc dữ liệu trước/sau..."
        )
        self.search.returnPressed.connect(self.refresh)
        row1.addWidget(self.search, 1)

        self.user = QComboBox()
        self.user.setMinimumWidth(150)
        row1.addWidget(self.user)

        self.category = QComboBox()
        self.category.setMinimumWidth(150)
        row1.addWidget(self.category)

        self.status = QComboBox()
        self.status.addItem("Tất cả trạng thái", None)
        self.status.addItem("Thành công", True)
        self.status.addItem("Thất bại", False)
        row1.addWidget(self.status)
        filters.addLayout(row1)

        row2 = QHBoxLayout()
        today = QDate.currentDate()
        self.from_date = QDateEdit(today.addMonths(-1))
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("dd/MM/yyyy")
        self.to_date = QDateEdit(today)
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("dd/MM/yyyy")

        row2.addWidget(QLabel("Từ ngày"))
        row2.addWidget(self.from_date)
        row2.addWidget(QLabel("Đến ngày"))
        row2.addWidget(self.to_date)

        load_btn = QPushButton("Lọc nhật ký")
        load_btn.setObjectName("primary")
        load_btn.clicked.connect(self.refresh)
        row2.addWidget(load_btn)

        all_btn = QPushButton("30 ngày gần nhất")
        all_btn.setObjectName("secondary")
        all_btn.clicked.connect(self.reset_period)
        row2.addWidget(all_btn)
        row2.addStretch()

        txt_btn = QPushButton("Xuất TXT")
        txt_btn.setObjectName("secondary")
        txt_btn.clicked.connect(self.export_txt)
        row2.addWidget(txt_btn)

        excel_btn = QPushButton("Xuất Excel")
        excel_btn.setObjectName("success")
        excel_btn.clicked.connect(self.export_excel)
        row2.addWidget(excel_btn)

        self.clear_btn = QPushButton("Dọn nhật ký")
        self.clear_btn.setObjectName("danger")
        self.clear_btn.setVisible(has_permission("clear_activity"))
        self.clear_btn.clicked.connect(self.clear_logs)
        row2.addWidget(self.clear_btn)
        filters.addLayout(row2)
        root.addWidget(filter_card)

        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        summary_row = QHBoxLayout()
        summary_row.setContentsMargins(14, 11, 14, 8)
        self.summary = QLabel("0 bản ghi")
        self.summary.setObjectName("summary")
        summary_row.addWidget(self.summary)
        summary_row.addStretch()
        hint = QLabel("Nhấp đúp một dòng để xem dữ liệu trước và sau")
        hint.setObjectName("summary")
        summary_row.addWidget(hint)
        table_layout.addLayout(summary_row)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "Thời gian", "Người dùng", "Vai trò", "Nhóm",
            "Trạng thái", "Thao tác", "Đối tượng", "Chi tiết",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.doubleClicked.connect(self.open_detail)
        header = self.table.horizontalHeader()
        for col in range(7):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.Stretch)
        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

    def _reload_filters(self):
        user_value = self.user.currentData()
        category_value = self.category.currentData()
        self.user.blockSignals(True)
        self.category.blockSignals(True)

        self.user.clear()
        self.user.addItem("Tất cả người dùng", "")
        for item in audit_users():
            self.user.addItem(item, item)

        self.category.clear()
        self.category.addItem("Tất cả nhóm", "")
        for item in audit_categories():
            self.category.addItem(item, item)

        self.user.setCurrentIndex(max(0, self.user.findData(user_value)))
        self.category.setCurrentIndex(max(0, self.category.findData(category_value)))
        self.user.blockSignals(False)
        self.category.blockSignals(False)

    def filter_values(self):
        return {
            "keyword": self.search.text().strip(),
            "username": self.user.currentData() or "",
            "category": self.category.currentData() or "",
            "start_date": self.from_date.date().toString("yyyy-MM-dd"),
            "end_date": self.to_date.date().toString("yyyy-MM-dd"),
            "success": self.status.currentData(),
        }

    def reset_period(self):
        today = QDate.currentDate()
        self.from_date.setDate(today.addDays(-30))
        self.to_date.setDate(today)
        self.refresh()

    def refresh(self):
        self._reload_filters()
        values = self.filter_values()
        self.rows = read_audit_logs(5000, **values)
        self.summary.setText(f"{len(self.rows):,} bản ghi")
        self.table.setRowCount(len(self.rows))

        for row_index, row in enumerate(self.rows):
            success = bool(int(row.get("success", 1) or 0))
            values = [
                row.get("created_at", ""),
                row.get("username") or "system",
                row.get("role", ""),
                row.get("category", ""),
                "Thành công" if success else "Thất bại",
                row.get("action", ""),
                f"{row.get('entity_type','')} #{row.get('entity_id','')}".strip(" #"),
                row.get("detail", ""),
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col == 0:
                    item.setData(Qt.UserRole, row)
                if col == 4:
                    item.setForeground(
                        Qt.darkGreen if success else Qt.red
                    )
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, col, item)

    def open_detail(self):
        row_index = self.table.currentRow()
        if row_index < 0 or row_index >= len(self.rows):
            return
        AuditDetailDialog(self.rows[row_index], self).exec()

    def export_txt(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Xuất nhật ký TXT",
            "nhat_ky_hoat_dong.txt", "Text (*.txt)"
        )
        if not path:
            return
        try:
            export_activity_logs(path, **self.filter_values())
            QMessageBox.information(self, "Thành công", f"Đã xuất nhật ký:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được", str(exc))

    def export_excel(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Xuất nhật ký Excel",
            "nhat_ky_hoat_dong.xlsx", "Excel (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_activity_logs_excel(path, **self.filter_values())
            QMessageBox.information(self, "Thành công", f"Đã xuất Excel:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được", str(exc))

    def clear_logs(self):
        if QMessageBox.question(
            self,
            "Xác nhận",
            "Dọn toàn bộ nhật ký hiện có? Hành động này chỉ dành cho Admin.",
        ) != QMessageBox.Yes:
            return
        try:
            clear_activity_logs()
            log_activity(
                "Dọn nhật ký",
                "Admin đã dọn nhật ký cũ",
                category="security",
            )
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, "Không có quyền", str(exc))
