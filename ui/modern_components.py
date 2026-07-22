from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QLabel, QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QHeaderView, QAbstractItemView, QWidget
)


def page_title(title: str, subtitle: str = ""):
    box = QVBoxLayout()
    box.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("title")
    s = QLabel(subtitle)
    s.setObjectName("subtitle")
    s.setWordWrap(True)
    box.addWidget(t)
    if subtitle:
        box.addWidget(s)
    return box


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "0", accent: str = "#2563EB"):
        super().__init__()
        self.setObjectName("statCard")
        self.setStyleSheet(f"""
            QFrame#statCard {{
                background:#FFFFFF;
                border:1px solid #E2E8F0;
                border-radius:16px;
            }}
            QLabel#statTitle {{
                color:#64748B;
                font-size:12px;
                font-weight:900;
                letter-spacing:0.3px;
                background:transparent;
            }}
            QLabel#statValue {{
                color:{accent};
                font-size:21px;
                font-weight:900;
                background:transparent;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 13, 16, 13)
        lay.setSpacing(4)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("statTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("statValue")
        lay.addWidget(self.title_label)
        lay.addWidget(self.value_label)


def polish_modern_table(table: QTableWidget) -> None:
    table.setAlternatingRowColors(True)
    table.setWordWrap(False)
    table.setShowGrid(True)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(46)
    table.verticalHeader().setMinimumSectionSize(42)
    table.horizontalHeader().setMinimumHeight(44)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.setStyleSheet(table.styleSheet() + """
        QTableWidget {
            alternate-background-color:#FBFDFF;
        }
        QTableWidget::item:selected {
            background:#DBEAFE;
            color:#0F172A;
        }
    """)


def make_toolbar_button(text: str, kind: str = "secondary") -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName(kind)
    btn.setCursor(Qt.PointingHandCursor)
    return btn


class StatusChip(QLabel):
    def __init__(self, text: str, tone: str = "blue"):
        super().__init__(text)
        colors = {
            "blue": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
            "green": ("#ECFDF5", "#047857", "#A7F3D0"),
            "red": ("#FEF2F2", "#B91C1C", "#FECACA"),
            "amber": ("#FFFBEB", "#B45309", "#FDE68A"),
            "gray": ("#F8FAFC", "#475569", "#E2E8F0"),
        }
        bg, fg, border = colors.get(tone, colors["blue"])
        self.setStyleSheet(f"""
            QLabel {{
                background:{bg};
                color:{fg};
                border:1px solid {border};
                border-radius:10px;
                padding:5px 9px;
                font-weight:900;
                font-size:12px;
            }}
        """)


class EmptyState(QFrame):
    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        self.setObjectName("emptyState")
        self.setStyleSheet("""
            QFrame#emptyState {
                background:#FFFFFF;
                border:1px dashed #CBD5E1;
                border-radius:16px;
            }
            QLabel#emptyTitle {
                color:#0F172A;
                font-size:17px;
                font-weight:900;
            }
            QLabel#emptySub {
                color:#64748B;
                font-size:13px;
                font-weight:700;
            }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 22)
        lay.setSpacing(5)
        t = QLabel(title)
        t.setObjectName("emptyTitle")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("emptySub")
            s.setAlignment(Qt.AlignCenter)
            s.setWordWrap(True)
            lay.addWidget(s)


def fix_action_table(table: QTableWidget, action_col: int | None = None, action_width: int = 176, row_height: int = 52) -> None:
    """Chuẩn hóa bảng có nút thao tác để chữ/nút không bị che ở mọi DPI."""
    polish_modern_table(table)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.verticalHeader().setDefaultSectionSize(max(56, row_height))
    table.verticalHeader().setMinimumSectionSize(max(52, row_height))
    if action_col is not None:
        table.horizontalHeader().setStretchLastSection(False)
        table.horizontalHeader().setSectionResizeMode(action_col, QHeaderView.Fixed)
        table.setColumnWidth(action_col, max(160, action_width))
        QTimer.singleShot(0, lambda t=table, c=action_col: _resize_action_column_to_contents(t, c))


def _resize_action_column_to_contents(table: QTableWidget, action_col: int) -> None:
    try:
        width = max(160, table.columnWidth(action_col))
        for row in range(min(table.rowCount(), 50)):
            widget = table.cellWidget(row, action_col)
            if widget is None:
                continue
            widget.ensurePolished()
            width = max(width, widget.sizeHint().width() + 16)
            table.setRowHeight(row, max(table.rowHeight(row), widget.sizeHint().height() + 8, 56))
        table.setColumnWidth(action_col, min(width, 420))
    except RuntimeError:
        pass


def normalize_page_tables(root: QWidget, row_height: int = 52) -> None:
    """Chuẩn hóa bảng nhưng tôn trọng kích thước riêng của từng màn."""
    for table in root.findChildren(QTableWidget):
        current_row_height = table.verticalHeader().defaultSectionSize()
        polish_modern_table(table)
        final_row_height = max(row_height, current_row_height)
        table.verticalHeader().setDefaultSectionSize(final_row_height)
        table.verticalHeader().setMinimumSectionSize(final_row_height)
        table.horizontalHeader().setMinimumHeight(44)
        table.setWordWrap(False)


def normalize_page_buttons(root: QWidget) -> None:
    """Chuẩn hóa nút để không quá cao/thấp và không bị che chữ ở DPI cao."""
    width_by_text = {
        "Sửa": 72,
        "Xóa": 72,
        "In lại": 86,
        "Reset điểm": 118,
        "Trả nợ": 96,
        "Lịch sử": 92,
        "Khôi phục cài đặt gốc": 190,
        "Nhập Excel": 112,
        "Xuất Excel": 112,
        "File mẫu": 96,
        "Làm mới": 92,
    }
    for btn in root.findChildren(QPushButton):
        if btn.minimumHeight() < 38:
            btn.setMinimumHeight(38)
        btn.setFocusPolicy(Qt.StrongFocus)
        text = btn.text().strip()
        if text and not btn.toolTip().strip():
            btn.setToolTip(text)
        min_width = width_by_text.get(text)
        if min_width and btn.minimumWidth() < min_width:
            btn.setMinimumWidth(min_width)
        btn.setCursor(Qt.PointingHandCursor)


def normalize_page_geometry(root: QWidget) -> None:
    """Áp dụng lại hình học sau khi trang đã hiện, đổi kích thước hoặc đổi DPI."""
    normalize_page_tables(root)
    normalize_page_buttons(root)
    for table in root.findChildren(QTableWidget):
        table.horizontalHeader().setMinimumHeight(44)
        table.viewport().update()
        table.updateGeometry()
    root.updateGeometry()


def build_action_cell(buttons, *, margins=(8, 6, 8, 6), spacing=8, min_height=56) -> QWidget:
    """Tạo ô thao tác cân giữa, không để viền nút bị cắt ở DPI 125%-150%."""
    box = QWidget()
    box.setObjectName("actionCell")
    box.setMinimumHeight(max(56, min_height))
    box.setStyleSheet("QWidget#actionCell { background: transparent; border: none; }")
    layout = QHBoxLayout(box)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    layout.setAlignment(Qt.AlignCenter)
    layout.addStretch(1)
    for button in buttons:
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.StrongFocus)
        button.setMinimumHeight(max(38, button.minimumHeight()))
        layout.addWidget(button, 0, Qt.AlignVCenter)
    layout.addStretch(1)
    return box
