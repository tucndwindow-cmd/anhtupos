from pathlib import Path
import json

from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QScrollArea, QWidget
)
from services.auth_service import current_user


MENU_GROUPS = [
    ("BÁN HÀNG", [
        ("dashboard", "Tổng quan"),
        ("sales", "Bán hàng"),
        ("invoices", "Hóa đơn"),
        ("shifts", "Chốt ca"),
    ]),
    ("HÀNG HÓA", [
        ("products", "Sản phẩm"),
        ("inventory", "Kho hàng"),
        ("labels", "In tem mã vạch"),
        ("purchases", "Nhập hàng"),
        ("purchase_history", "Lịch sử nhập"),
    ]),
    ("ĐỐI TÁC", [
        ("customers", "Khách hàng"),
        ("suppliers", "Nhà cung cấp"),
        ("debts", "Công nợ"),
        ("cashbook", "Sổ quỹ"),
    ]),
    ("QUẢN TRỊ", [
        ("reports", "Báo cáo"),
        ("bi", "Phân tích BI"),
        ("hkd_accounting", "Sổ kế toán HKD"),
        ("activity", "Nhật ký"),
        ("staff", "Nhân viên"),
        ("settings", "Cài đặt"),
    ]),
]


def _app_version() -> str:
    try:
        path = Path(__file__).resolve().parents[2] / "version.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        return str(data.get("version", "")).strip() or "3.x"
    except Exception:
        return "3.x"


class Sidebar(QFrame):
    page_selected = Signal(str)

    def __init__(self):
        super().__init__()
        self.buttons = {}
        self.setFixedWidth(226)
        self.setObjectName("sidebar")
        self.setStyleSheet("""
            QFrame#sidebar {
                background:#061B3B;
                border:none;
                border-right:1px solid #0E315E;
            }
            QFrame#sidebar QLabel { background:transparent; border:none; }
            QLabel#brand {
                color:#FFFFFF; font-size:17px; font-weight:900;
                letter-spacing:.4px;
            }
            QLabel#edition {
                color:#C7D7EC; font-size:11px; font-weight:700;
            }
            QLabel#version {
                background:#0B63E6; color:#FFFFFF; border-radius:7px;
                padding:2px 7px; font-size:10px; font-weight:900;
            }
            QLabel#group {
                color:#7292BA; font-size:10px; font-weight:900;
                padding:13px 12px 4px 12px; letter-spacing:1px;
            }
            QPushButton {
                background:transparent; color:#E5EDF8; text-align:left;
                border:none; border-radius:6px; padding:8px 12px;
                font-size:13px; font-weight:700; min-height:34px;
            }
            QPushButton:hover {
                background:#0C2A55; color:#FFFFFF;
            }
            QPushButton[active="true"] {
                background:#0D5DC7; color:#FFFFFF; font-weight:900;
                border-left:3px solid #38A5FF;
                padding-left:9px;
            }
            QFrame#brandMark {
                background:#0B63E6; border:none; border-radius:9px;
            }
            QLabel#brandGlyph {
                color:#FFFFFF; font-size:18px; font-weight:900;
            }
            QFrame#account {
                background:#0A244A; border:1px solid #153A68; border-radius:11px;
            }
            QLabel#accountName { color:#FFFFFF; font-weight:900; font-size:12px; }
            QLabel#accountRole { color:#8EABD0; font-size:10px; font-weight:700; }
            QScrollArea { border:none; background:transparent; }
            QScrollBar:vertical {
                background:transparent; width:7px; margin:2px 0;
            }
            QScrollBar::handle:vertical {
                background:#244A78; border-radius:3px; min-height:30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height:0px;
            }
        """)
        self._build()

    @staticmethod
    def _icon_path(key: str) -> Path:
        return Path(__file__).resolve().parents[2] / "assets" / "nav" / f"{key}.svg"

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 14, 10, 10)
        root.setSpacing(8)

        brand_line = QHBoxLayout()
        brand_line.setContentsMargins(7, 0, 5, 8)
        brand_line.setSpacing(10)

        mark = QFrame()
        mark.setObjectName("brandMark")
        mark.setFixedSize(38, 38)
        mark_layout = QVBoxLayout(mark)
        mark_layout.setContentsMargins(0, 0, 0, 0)
        glyph = QLabel("A")
        glyph.setObjectName("brandGlyph")
        glyph.setAlignment(Qt.AlignCenter)
        mark_layout.addWidget(glyph)
        brand_line.addWidget(mark)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand = QLabel("AN TU POS")
        brand.setObjectName("brand")
        lower = QHBoxLayout()
        lower.setSpacing(7)
        edition = QLabel("Professional")
        edition.setObjectName("edition")
        version = QLabel(f"v{_app_version()}")
        version.setObjectName("version")
        lower.addWidget(edition)
        lower.addWidget(version)
        lower.addStretch()
        brand_text.addWidget(brand)
        brand_text.addLayout(lower)
        brand_line.addLayout(brand_text, 1)
        root.addLayout(brand_line)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background:#153A68;border:none;")
        root.addWidget(divider)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setStyleSheet("background:transparent;")
        menu = QVBoxLayout(body)
        menu.setContentsMargins(0, 1, 0, 1)
        menu.setSpacing(2)

        user = current_user()
        for group_name, entries in MENU_GROUPS:
            visible = [(key, text) for key, text in entries if user.can(key)]
            if not visible:
                continue

            group = QLabel(group_name)
            group.setObjectName("group")
            menu.addWidget(group)

            for key, text in visible:
                btn = QPushButton(text)
                btn.setProperty("active", False)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                btn.setIcon(QIcon(str(self._icon_path(key))))
                btn.setIconSize(QSize(19, 19))
                btn.clicked.connect(lambda checked=False, k=key: self.on_menu_clicked(k))
                menu.addWidget(btn)
                self.buttons[key] = btn

        menu.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        cu = current_user()
        account = QFrame()
        account.setObjectName("account")
        acc = QVBoxLayout(account)
        acc.setContentsMargins(12, 9, 12, 9)
        acc.setSpacing(2)
        name = QLabel(cu.username)
        name.setObjectName("accountName")
        role = QLabel(cu.role_label)
        role.setObjectName("accountRole")
        acc.addWidget(name)
        acc.addWidget(role)
        root.addWidget(account)
        self._account_panel = account
        self._brand_text_layout = brand_text

    def set_compact(self, compact: bool):
        """Thu gọn an toàn khi cửa sổ hẹp hoặc Windows đang scale cao."""
        self.setFixedWidth(198 if compact else 226)
        for button in self.buttons.values():
            button.setIconSize(QSize(17, 17) if compact else QSize(19, 19))
        if hasattr(self, "_account_panel"):
            self._account_panel.setVisible(not compact)

    def set_active(self, key):
        for item_key, btn in self.buttons.items():
            btn.setProperty("active", item_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def on_menu_clicked(self, key):
        self.set_active(key)
        self.page_selected.emit(key)

    def select(self, key):
        self.set_active(key)
