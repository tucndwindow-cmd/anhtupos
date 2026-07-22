from core.startup_stability import (
    acquire_single_instance,
    install_crash_logging,
    preflight_database,
    write_startup_report,
)


def main() -> int:
    install_crash_logging()
    if not acquire_single_instance():
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication([])
            QMessageBox.information(None, "AN TU POS", "Phần mềm đang chạy. Không cần mở thêm cửa sổ thứ hai.")
        except Exception:
            pass
        return 2

    report = preflight_database()
    write_startup_report(report)
    if not report.get("ok"):
        raise RuntimeError(f"Cơ sở dữ liệu không đạt kiểm tra an toàn: {report.get('integrity')}")

    from core.app import start
    start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
