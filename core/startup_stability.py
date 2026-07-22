from __future__ import annotations

import ctypes
import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.paths import LOG_DIR, ensure_app_dirs, safe_backup_database

_MUTEX_HANDLE: Optional[int] = None
_MUTEX_NAME = "Global\\ANTU_POS_Professional_3_1_6"


def install_crash_logging() -> None:
    """Ghi lỗi chưa xử lý vào AppData thay vì để ứng dụng tắt không rõ nguyên nhân."""
    ensure_app_dirs()

    def _hook(exc_type, exc_value, exc_tb):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = Path(LOG_DIR) / f"crash_{stamp}.log"
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        target.write_text(text, encoding="utf-8")
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


def acquire_single_instance() -> bool:
    """Ngăn mở trùng nhiều tiến trình Desktop trên Windows, giảm SQLite lock."""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    if not handle:
        return True
    _MUTEX_HANDLE = handle
    ERROR_ALREADY_EXISTS = 183
    return kernel32.GetLastError() != ERROR_ALREADY_EXISTS


def preflight_database() -> dict:
    """Kiểm tra nhanh DB trước khi mở giao diện và tự tạo backup khởi động."""
    from database import get_connection

    result = {"ok": False, "integrity": "unknown", "backup": None}
    conn = get_connection()
    try:
        row = conn.execute("PRAGMA quick_check").fetchone()
        integrity = row[0] if row else "unknown"
        result["integrity"] = integrity
        result["ok"] = integrity == "ok"
        if result["ok"]:
            result["backup"] = safe_backup_database("startup")
    finally:
        conn.close()
    return result


def write_startup_report(data: dict) -> None:
    ensure_app_dirs()
    target = Path(LOG_DIR) / "last_startup_report.json"
    payload = {"time": datetime.now().isoformat(timespec="seconds"), **data}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
