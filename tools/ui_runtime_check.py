from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="antu_pos_ui_check_"))

from PySide6.QtWidgets import QApplication
from core.migrations import run_migrations
from services.auth_service import login
from ui.pages.dashboard_page import DashboardPage
from ui.pages.sales_page import SalesPage
from ui.pages.products_page import ProductsPage
from ui.pages.invoices_page import InvoicesPage
from ui.pages.inventory_page import InventoryPage
from ui.pages.labels_page import LabelsPage
from ui.pages.purchases_page import PurchasesPage
from ui.pages.purchase_history_page import PurchaseHistoryPage
from ui.pages.customers_page import CustomersPage
from ui.pages.suppliers_page import SuppliersPage
from ui.pages.debts_page import DebtsPage
from ui.pages.shifts_page import ShiftsPage
from ui.pages.reports_page import ReportsPage
from ui.pages.activity_page import ActivityPage
from ui.pages.staff_page import StaffPage
from ui.pages.settings_page import SettingsPage


PAGES = [
    ("dashboard", DashboardPage),
    ("sales", SalesPage),
    ("products", ProductsPage),
    ("invoices", InvoicesPage),
    ("inventory", InventoryPage),
    ("labels", LabelsPage),
    ("purchases", PurchasesPage),
    ("purchase_history", PurchaseHistoryPage),
    ("customers", CustomersPage),
    ("suppliers", SuppliersPage),
    ("debts", DebtsPage),
    ("shifts", ShiftsPage),
    ("reports", ReportsPage),
    ("activity", ActivityPage),
    ("staff", StaffPage),
    ("settings", SettingsPage),
]


def main() -> int:
    run_migrations(create_backup=False)
    login("admin", "admin123")
    app = QApplication.instance() or QApplication([])
    failed = []
    for key, cls in PAGES:
        try:
            page = cls()
            page.resize(1200, 720)
            page.show()
            app.processEvents()
            page.hide()
            page.deleteLater()
            print(f"[OK] {key}")
        except Exception as exc:
            failed.append((key, exc, traceback.format_exc()))
            print(f"[FAIL] {key}: {type(exc).__name__}: {exc}")
    if failed:
        print("\n=== UI RUNTIME CHECK FAILED ===")
        for key, exc, tb in failed:
            print(f"\n--- {key}: {type(exc).__name__}: {exc} ---")
            print(tb)
        return 1
    print("=== UI RUNTIME CHECK PASS ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
