import sys
import os
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QIcon

from core.license_manager import is_activated
from theme.style import APP_STYLE
from ui.license_dialog import LicenseDialog
from ui.main_window import MainWindow
from ui.login_dialog import LoginDialog
from ui.change_password_dialog import ChangePasswordDialog
from ui.first_run_wizard import FirstRunWizard
from core.migrations import run_migrations
from core.paths import BASE_DIR
from core.error_handler import install_global_exception_hook, setup_logging, write_startup_snapshot, log_info, log_exception
from core.system_diagnostics import startup_health_summary, export_diagnostic_report
from core.updater import confirm_update_startup
from ui.ui_polish import install_global_ui_polish
from mobile_server.service import mobile_server_service, connection_info
from core.session_recovery import mark_app_started, mark_app_closed_cleanly
from core.data_protection import backup_after_unclean_shutdown
from services.settings_service import is_first_run_completed


def _set_windows_app_id():
    """Keep the taskbar icon/group stable on Windows."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "TongKhoAnhTu.ANTUPOS.Professional.V2"
        )
    except Exception:
        pass


def start():
    _set_windows_app_id()
    setup_logging()
    install_global_exception_hook(show_dialog=True)
    write_startup_snapshot()
    log_info("AN TU POS starting")
    previous_unclean = mark_app_started()
    if previous_unclean:
        log_info("Previous application run was not closed cleanly")
    try:
        run_migrations()
        if previous_unclean:
            try:
                recovery_backup = backup_after_unclean_shutdown()
                log_info("Created recovery snapshot after unclean shutdown", path=recovery_backup)
            except Exception as backup_exc:
                # Không chặn mở phần mềm; SQLite vẫn tự recovery bằng WAL/transaction.
                log_exception("Unclean shutdown recovery backup failed", backup_exc)
        confirm_update_startup()
    except Exception as exc:
        log_exception("Migration error", exc)
        raise

    app = QApplication(sys.argv)
    app.setApplicationName("AN TU POS")
    app.setOrganizationName("AN TU POS")
    icon_path = BASE_DIR / "assets" / "app_icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setStyleSheet(APP_STYLE)
    install_global_ui_polish(app)

    try:
        health = startup_health_summary()
        if not health.get("ok", True):
            report = export_diagnostic_report()
            issues = "\n- ".join(health.get("issues", []))
            QMessageBox.warning(
                None,
                "AN TU POS - Cần kiểm tra hệ thống",
                "Phần mềm phát hiện vấn đề cần kiểm tra:\n- "
                + issues
                + "\n\nKhông có dữ liệu nào bị tự động xóa hoặc khôi phục."
                + f"\nBáo cáo kỹ thuật:\n{report}",
            )
            log_info("Startup health warning", issues=health.get("issues", []), report=str(report))
    except Exception as exc:
        log_exception("Startup health check error", exc)

    if not is_activated():
        dialog = LicenseDialog()
        if dialog.exec() != LicenseDialog.Accepted:
            mark_app_closed_cleanly()
            sys.exit(0)

    if not is_first_run_completed():
        wizard = FirstRunWizard()
        if wizard.exec() != FirstRunWizard.Accepted:
            mark_app_closed_cleanly()
            sys.exit(0)

    login_dialog = LoginDialog()
    if login_dialog.exec() != LoginDialog.Accepted:
        mark_app_closed_cleanly()
        sys.exit(0)

    if getattr(login_dialog.user, "must_change_password", False):
        change_dialog = ChangePasswordDialog(login_dialog.user, required=True)
        if change_dialog.exec() != ChangePasswordDialog.Accepted:
            mark_app_closed_cleanly()
            sys.exit(0)

    # Mobile API starts after a valid license and employee login.
    try:
        if mobile_server_service.start():
            info = connection_info()
            log_info("Mobile API started", url=info.base_url, port=info.port)
        else:
            log_info("Mobile API disabled")
    except Exception as exc:
        log_exception("Mobile API startup error", exc)

    window = MainWindow()
    window.showMaximized()
    try:
        code = app.exec()
        mark_app_closed_cleanly()
        log_info("AN TU POS closed", exit_code=code)
        sys.exit(code)
    except Exception as exc:
        log_exception("Qt event loop error", exc)
        raise
