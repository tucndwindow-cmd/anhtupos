from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from core.paths import LOG_DIR, ensure_app_dirs

_LOGGER_READY = False


def setup_logging() -> Path:
    """Khởi tạo file log để ghi lỗi chạy thực tế trên máy bán hàng.

    Log nằm trong %LOCALAPPDATA%/AN TU POS/logs nên cài lại hoặc update phần mềm
    không làm mất lịch sử lỗi. Hàm này an toàn khi gọi nhiều lần.
    """
    global _LOGGER_READY
    ensure_app_dirs()
    log_file = LOG_DIR / "antu_pos_runtime.log"
    if not _LOGGER_READY:
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        handler = RotatingFileHandler(
            str(log_file),
            maxBytes=2 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        ))
        root.addHandler(handler)
        _LOGGER_READY = True
    return log_file


def log_info(message: str, **extra: Any) -> None:
    setup_logging()
    if extra:
        logging.info("%s | %s", message, extra)
    else:
        logging.info(message)


def log_exception(message: str, exc: BaseException | None = None) -> None:
    setup_logging()
    if exc is None:
        logging.exception(message)
    else:
        logging.error("%s: %s\n%s", message, exc, "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


def install_global_exception_hook(show_dialog: bool = True) -> None:
    """Bắt lỗi chưa xử lý để phần mềm có log rõ ràng thay vì thoát im lặng."""
    setup_logging()

    def _hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logging.critical("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))
        if show_dialog:
            try:
                from PySide6.QtWidgets import QApplication, QMessageBox
                app = QApplication.instance()
                if app is not None:
                    error_name = getattr(exc_type, "__name__", "Exception")
                    error_text = str(exc_value or "").strip()
                    if len(error_text) > 260:
                        error_text = error_text[:257] + "..."
                    QMessageBox.critical(
                        None,
                        "AN TU POS - Lỗi hệ thống",
                        "Phần mềm vừa gặp lỗi chưa xử lý.\n\n"
                        f"Lỗi: {error_name}\n"
                        f"Chi tiết: {error_text or 'Không có mô tả'}\n\n"
                        "Bạn hãy gửi file log cho kỹ thuật để kiểm tra.\n"
                        f"File log:\n{LOG_DIR / 'antu_pos_runtime.log'}",
                    )
            except Exception:
                pass

    sys.excepthook = _hook


def write_startup_snapshot() -> Path:
    """Ghi nhanh thông tin môi trường để hỗ trợ sửa lỗi Windows thực tế."""
    ensure_app_dirs()
    target = LOG_DIR / "startup_snapshot.txt"
    try:
        import platform
        from core.paths import BASE_DIR, DB_PATH, APP_DATA_DIR
        lines = [
            f"created_at={datetime.now().isoformat(timespec='seconds')}",
            f"python={sys.version}",
            f"platform={platform.platform()}",
            f"frozen={getattr(sys, 'frozen', False)}",
            f"base_dir={BASE_DIR}",
            f"app_data_dir={APP_DATA_DIR}",
            f"db_path={DB_PATH}",
            f"db_exists={Path(DB_PATH).exists()}",
            f"db_size={Path(DB_PATH).stat().st_size if Path(DB_PATH).exists() else 0}",
        ]
        target.write_text("\n".join(lines), encoding="utf-8")
    except Exception as exc:
        log_exception("Không ghi được startup snapshot", exc)
    return target
