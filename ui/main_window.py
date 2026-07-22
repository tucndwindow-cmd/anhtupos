from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QMessageBox, QLabel, QApplication
from ui.widgets.sidebar import Sidebar
from ui.widgets.topbar import Topbar
from PySide6.QtGui import QShortcut, QKeySequence
from ui.pages.dashboard_page import DashboardPage
from ui.pages.sales_page import SalesPage
from ui.pages.products_page import ProductsPage
from ui.pages.invoices_page import InvoicesPage
from ui.pages.inventory_page import InventoryPage
from ui.pages.customers_page import CustomersPage
from ui.pages.suppliers_page import SuppliersPage
from ui.pages.purchases_page import PurchasesPage
from ui.pages.purchase_history_page import PurchaseHistoryPage
from ui.pages.reports_page import ReportsPage
from ui.pages.bi_page import BIPage
from ui.pages.settings_page import SettingsPage
from ui.pages.activity_page import ActivityPage
from ui.pages.debts_page import DebtsPage
from ui.pages.staff_page import StaffPage
from ui.pages.labels_page import LabelsPage
from ui.pages.shifts_page import ShiftsPage
from ui.pages.cashbook_page import CashbookPage
from ui.pages.hkd_accounting_page import HKDAccountingPage
from ui.pages.placeholder_page import PlaceholderPage
from core.updater import get_update_config, check_for_update, get_current_version
from services.settings_service import load_settings
from core.backup_manager import run_auto_backup_if_due
from core.data_protection import periodic_backup_tick, record_sale_and_backup_if_due
from ui.update_dialog import UpdateDialog
from ui.ui_polish import apply_widget_polish
from ui.modern_components import normalize_page_tables, normalize_page_buttons, normalize_page_geometry
from ui.feedback import ToastManager, busy_overlay
from services.auth_service import current_user
from core.error_handler import log_exception


PAGE_TITLES = {
    "dashboard": "Tổng quan",
    "sales": "Bán hàng",
    "products": "Sản phẩm",
    "invoices": "Hóa đơn",
    "inventory": "Kho hàng",
    "labels": "In tem mã vạch",
    "purchases": "Nhập hàng",
    "purchase_history": "Lịch sử nhập",
    "customers": "Khách hàng",
    "suppliers": "Nhà cung cấp",
    "debts": "Công nợ",
    "shifts": "Chốt ca",
    "cashbook": "Sổ quỹ",
    "reports": "Báo cáo",
    "bi": "Phân tích BI",
    "hkd_accounting": "Sổ kế toán HKD",
    "activity": "Nhật ký",
    "staff": "Nhân viên",
    "settings": "Cài đặt",
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"AN TU POS Professional {get_current_version().get('version', '3.1.5')}")
        self.resize(1366, 768)
        self.setMinimumSize(1024, 640)
        self.pages = {}
        self._opening_page = False
        self._geometry_timer = QTimer(self)
        self._geometry_timer.setSingleShot(True)
        self._geometry_timer.timeout.connect(self._normalize_current_page)
        self._build()
        self.toast_manager = ToastManager(self)
        self._setup_shortcuts()
        self.open_page("dashboard")
        QTimer.singleShot(1200, self.run_auto_backup_on_start)
        self._data_protection_timer = QTimer(self)
        self._data_protection_timer.setInterval(60_000)
        self._data_protection_timer.timeout.connect(self.run_periodic_data_protection)
        self._data_protection_timer.start()
        QTimer.singleShot(0, self._apply_responsive_shell)
        QTimer.singleShot(1500, self.check_update_on_start)

    def _build(self):
        root = QWidget()
        root.setObjectName("appRoot")
        root.setStyleSheet("""
            QWidget#appRoot { background:#F5F7FB; }
            QStackedWidget { background:#F5F7FB; }
            QStatusBar#commercialStatusBar {
                background:#FFFFFF; color:#738095;
                border-top:1px solid #E4EAF2; min-height:25px;
            }
            QStatusBar#commercialStatusBar QLabel {
                color:#738095; font-size:11px; font-weight:600;
            }
        """)
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.open_page)
        layout.addWidget(self.sidebar)

        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        self.topbar = Topbar()
        self.stack = QStackedWidget()
        main.addWidget(self.topbar)
        main.addWidget(self.stack, stretch=1)
        layout.addLayout(main, stretch=1)

        # Module 69: thanh trạng thái thương mại thống nhất.
        status = self.statusBar()
        status.setObjectName("commercialStatusBar")
        status.setSizeGripEnabled(False)
        self.status_page = QLabel("Tổng quan")
        self.status_page.setObjectName("statusPage")
        self.status_hint = QLabel("Sẵn sàng")
        self.status_hint.setObjectName("statusHint")
        self.status_user = QLabel("")
        self.status_user.setObjectName("statusUser")
        status.addWidget(self.status_hint, 1)
        status.addPermanentWidget(self.status_page)
        status.addPermanentWidget(self.status_user)
        try:
            user = current_user()
            display_name = getattr(user, "full_name", "") or getattr(user, "username", "") or "Người dùng"
            self.status_user.setText(f"  •  {display_name}")
        except Exception:
            self.status_user.setText("")

    def notify(self, message, kind="info", duration=3200):
        """Display non-blocking, consistent feedback from any page."""
        return self.toast_manager.show(message, kind, duration)

    def _setup_shortcuts(self):
        """Phím tắt nhất quán giúp thao tác nhanh mà không thay đổi nghiệp vụ."""
        shortcuts = {
            "Alt+1": "dashboard",
            "Alt+2": "sales",
            "Alt+3": "products",
            "Alt+4": "invoices",
            "Alt+5": "inventory",
            "Alt+6": "customers",
            "Alt+7": "reports",
        }
        self._navigation_shortcuts = []
        for sequence, page_key in shortcuts.items():
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ApplicationShortcut)
            shortcut.activated.connect(lambda key=page_key: self.open_page(key))
            self._navigation_shortcuts.append(shortcut)

        refresh_shortcut = QShortcut(QKeySequence("F5"), self)
        refresh_shortcut.setContext(Qt.ApplicationShortcut)
        refresh_shortcut.activated.connect(self.refresh_current_page)
        self._navigation_shortcuts.append(refresh_shortcut)

    def refresh_current_page(self):
        """Làm mới trang hiện tại bằng F5 theo đúng phương thức mà trang cung cấp."""
        page = self.stack.currentWidget() if hasattr(self, "stack") else None
        if page is None:
            return
        for method_name in ("refresh_data", "refresh_all", "refresh", "load_all", "load_report", "load_data"):
            method = getattr(page, method_name, None)
            if callable(method):
                try:
                    self.statusBar().showMessage("Đang làm mới dữ liệu…")
                    QApplication.setOverrideCursor(Qt.WaitCursor)
                    method()
                    self.statusBar().showMessage("Đã cập nhật dữ liệu", 2500)
                    self.notify("Dữ liệu đã được làm mới.", "success", 2200)
                except Exception as exc:
                    log_exception("Refresh current page failed", exc)
                    self.statusBar().showMessage("Không thể làm mới dữ liệu", 3500)
                finally:
                    QApplication.restoreOverrideCursor()
                return
        self.statusBar().showMessage("Trang này không cần làm mới", 2200)

    def _create_page(self, key):
        if key == "dashboard":
            page = DashboardPage()
            page.page_requested.connect(self.open_page)
            return page
        if key == "sales":
            page = SalesPage()
            page.sale_completed.connect(self.on_sale_completed)
            return page
        if key == "products":
            return ProductsPage()
        if key == "invoices":
            return InvoicesPage()
        if key == "inventory":
            return InventoryPage()
        if key == "labels":
            return LabelsPage()
        if key == "customers":
            return CustomersPage()
        if key == "suppliers":
            return SuppliersPage()
        if key == "debts":
            return DebtsPage()
        if key == "shifts":
            return ShiftsPage()
        if key == "cashbook":
            return CashbookPage()
        if key == "purchases":
            return PurchasesPage()
        if key == "purchase_history":
            return PurchaseHistoryPage()
        if key == "reports":
            return ReportsPage()
        if key == "bi":
            return BIPage()
        if key == "hkd_accounting":
            return HKDAccountingPage()
        if key == "staff":
            return StaffPage()
        if key == "settings":
            return SettingsPage()
        if key == "activity":
            return ActivityPage()
        return PlaceholderPage(PAGE_TITLES.get(key, key))



    def _backup_preferences(self):
        settings = load_settings()
        enabled = str(settings.get("auto_backup", "True")) == "True"
        interval = settings.get("backup_time", "10m") or "10m"
        try:
            every_sales = int(settings.get("backup_every_sales", 20) or 20)
        except Exception:
            every_sales = 20
        return enabled, interval, every_sales

    def run_periodic_data_protection(self):
        try:
            enabled, interval, _ = self._backup_preferences()
            path = periodic_backup_tick(enabled, interval)
            if path:
                self.statusBar().showMessage("Đã tạo snapshot dữ liệu tự động", 3000)
        except Exception as exc:
            log_exception("Periodic data protection failed", exc)

    def on_sale_completed(self):
        self.refresh_dashboard()
        try:
            enabled, _, every_sales = self._backup_preferences()
            path = record_sale_and_backup_if_due(enabled, every_sales)
            if path:
                self.statusBar().showMessage("Đã sao lưu sau chu kỳ hóa đơn", 3000)
        except Exception as exc:
            # Hóa đơn đã commit; lỗi backup không được làm người dùng hiểu nhầm thanh toán lỗi.
            log_exception("Sale-count backup failed", exc)

    def run_auto_backup_on_start(self):
        try:
            s = load_settings()
            enabled = str(s.get("auto_backup", "True")) == "True"
            interval = s.get("backup_time", "10m") or "10m"
            path = run_auto_backup_if_due(enabled, interval)
            if path:
                print("Auto backup created:", path)
                self.statusBar().showMessage("Đã sao lưu dữ liệu tự động an toàn", 3500)
        except Exception as e:
            # Không chặn mở phần mềm nếu backup tự động lỗi.
            print("Auto backup error:", e)
            self.statusBar().showMessage("Sao lưu tự động chưa hoàn tất", 3500)

    def check_update_on_start(self):
        try:
            cfg = get_update_config()
            if not cfg.get("check_on_start", True):
                return
            info = check_for_update()
            if info.get("available"):
                dialog = UpdateDialog(info, self)
                dialog.exec()
        except Exception as e:
            # Không chặn người dùng bán hàng nếu server cập nhật lỗi.
            print("Update check error:", e)
            self.statusBar().showMessage("Không thể kiểm tra cập nhật lúc này", 3500)

    def check_update_manual(self):
        try:
            info = check_for_update()
            if info.get("available"):
                dialog = UpdateDialog(info, self)
                dialog.exec()
            else:
                self.notify(info.get("message", "Không có bản cập nhật mới."), "info")
        except Exception as e:
            self.notify(str(e), "warning", 4200)

    def refresh_dashboard(self):
        """Làm mới các trang liên quan sau khi bán hàng/nhập hàng.

        Hàm này được gọi sau khi thanh toán thành công để Tổng quan, Hóa đơn,
        Kho hàng và Nhật ký hiển thị dữ liệu mới mà không cần bấm Làm mới.
        """
        refresh_methods = {
            "dashboard": "refresh_data",
            "invoices": "load_all",
            "inventory": "refresh_all",
            "activity": "refresh",
            "debts": "refresh_all",
            "reports": "load_report",
            "shifts": "refresh_all",
        }
        for key, method in refresh_methods.items():
            page = self.pages.get(key)
            if page and hasattr(page, method):
                try:
                    getattr(page, method)()
                except Exception as exc:
                    print(f"Refresh {key} error:", exc)

    def _normalize_current_page(self):
        page = self.stack.currentWidget() if hasattr(self, "stack") else None
        if page is not None:
            try:
                normalize_page_geometry(page)
            except Exception as exc:
                log_exception("Normalize current page failed", exc)

    def _apply_responsive_shell(self):
        compact = self.width() < 1220 or self.height() < 700
        try:
            self.sidebar.set_compact(compact)
            self.topbar.set_compact(compact)
        except Exception as exc:
            log_exception("Responsive shell failed", exc)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_responsive_shell()
        if hasattr(self, "toast_manager"):
            self.toast_manager.reposition()
        # Debounce để tránh giật khi người dùng kéo thay đổi kích thước cửa sổ.
        if hasattr(self, "_geometry_timer"):
            self._geometry_timer.start(120)

    def open_page(self, key):
        if self._opening_page:
            return
        self._opening_page = True
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if hasattr(self, "status_hint"):
                self.status_hint.setText(f"Đang mở {PAGE_TITLES.get(key, key)}…")
            if not current_user().can(key):
                self.notify("Tài khoản của bạn không có quyền mở chức năng này.", "warning")
                return
            if key not in self.pages:
                page = self._create_page(key)
                apply_widget_polish(page)
                normalize_page_tables(page)
                normalize_page_buttons(page)
                self.pages[key] = page
                self.stack.addWidget(page)
            self.stack.setCurrentWidget(self.pages[key])
            if key == "dashboard" and hasattr(self.pages[key], "refresh_data"):
                self.pages[key].refresh_data()
            title = PAGE_TITLES.get(key, key)
            self.topbar.set_title(title)
            self.sidebar.set_active(key)
            if hasattr(self, "status_page"):
                self.status_page.setText(title)
            if hasattr(self, "status_hint"):
                self.status_hint.setText("Sẵn sàng")
            QTimer.singleShot(0, self._normalize_current_page)
            QTimer.singleShot(180, self._normalize_current_page)
        except Exception as exc:
            log_exception(f"Open page failed: {key}", exc)
            self.notify(
                f"Không thể mở mục {PAGE_TITLES.get(key, key)}: {type(exc).__name__}: {str(exc)[:180]}",
                "error",
                5500,
            )
        finally:
            QApplication.restoreOverrideCursor()
            self._opening_page = False
