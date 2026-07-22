from __future__ import annotations

import os
import sys
from pathlib import Path

# Dùng cho kiểm thử nhanh trên máy kỹ thuật: mở QApplication ở chế độ offscreen,
# khởi tạo các page chính để phát hiện lỗi import, lỗi constructor và lỗi signal cơ bản.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.pages.dashboard_page import DashboardPage  # noqa: E402
from ui.pages.sales_page import SalesPage  # noqa: E402
from ui.pages.products_page import ProductsPage  # noqa: E402
from ui.pages.invoices_page import InvoicesPage  # noqa: E402
from ui.pages.inventory_page import InventoryPage  # noqa: E402
from ui.pages.customers_page import CustomersPage  # noqa: E402
from ui.pages.suppliers_page import SuppliersPage  # noqa: E402
from ui.pages.purchases_page import PurchasesPage  # noqa: E402
from ui.pages.purchase_history_page import PurchaseHistoryPage  # noqa: E402
from ui.pages.reports_page import ReportsPage  # noqa: E402
from ui.pages.activity_page import ActivityPage  # noqa: E402
from ui.pages.settings_page import SettingsPage  # noqa: E402


def main() -> None:
    app = QApplication.instance() or QApplication([])
    pages = [
        DashboardPage,
        SalesPage,
        ProductsPage,
        InvoicesPage,
        InventoryPage,
        CustomersPage,
        SuppliersPage,
        PurchasesPage,
        PurchaseHistoryPage,
        ReportsPage,
        ActivityPage,
        SettingsPage,
    ]
    created = []
    for cls in pages:
        widget = cls()
        widget.resize(1000, 650)
        created.append(widget)
        print(f"[OK] {cls.__name__}")
    for widget in created:
        widget.deleteLater()
    app.processEvents()
    print("UI SMOKE TEST PASS")


if __name__ == "__main__":
    main()
