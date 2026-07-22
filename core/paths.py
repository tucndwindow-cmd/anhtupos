from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path

APP_NAME = "AN TU POS"


def _base_dir() -> Path:
    """Thư mục chứa mã chạy hiện tại, dùng để tìm database đi kèm bản cài."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


BASE_DIR = _base_dir()
LOCALAPPDATA = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
APP_DATA_DIR = Path(LOCALAPPDATA) / APP_NAME
DATA_DIR = APP_DATA_DIR / "data"
BACKUP_DIR = APP_DATA_DIR / "backups"
LICENSE_DIR = APP_DATA_DIR / "license"
UPDATE_DIR = APP_DATA_DIR / "update"
LOG_DIR = APP_DATA_DIR / "logs"

DB_PATH = DATA_DIR / "antu_pos.db"
OLD_DB_PATH = APP_DATA_DIR / "antu_pos.db"
BUNDLED_DB_PATH = BASE_DIR / "antu_pos.db"

LICENSE_PATH = LICENSE_DIR / "license.key"
MACHINE_ID_PATH = LICENSE_DIR / "machine.id"
VERSION_FILE = BASE_DIR / "version.json"
LOCAL_VERSION_FILE = APP_DATA_DIR / "version.json"


def ensure_app_dirs() -> None:
    for folder in [APP_DATA_DIR, DATA_DIR, BACKUP_DIR, LICENSE_DIR, UPDATE_DIR, LOG_DIR]:
        folder.mkdir(parents=True, exist_ok=True)


def safe_backup_database(reason: str = "auto") -> str | None:
    """Tạo backup DB bằng sqlite backup API, an toàn hơn copy nóng khi DB đang mở."""
    ensure_app_dirs()
    if not DB_PATH.exists():
        return None
    from datetime import datetime
    target = BACKUP_DIR / f"backup_{reason}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    src = sqlite3.connect(str(DB_PATH))
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return str(target)


def migrate_database_to_appdata() -> None:
    """Đảm bảo dữ liệu thật luôn nằm trong AppData, không nằm trong thư mục cài đặt.

    Thứ tự ưu tiên:
    1. Nếu AppData/data/antu_pos.db đã có: dùng luôn.
    2. Nếu bản cũ có AppData/AN TU POS/antu_pos.db: chuyển sang data/antu_pos.db.
    3. Nếu thư mục chương trình có antu_pos.db mẫu: copy sang data/antu_pos.db.
    4. Nếu chưa có gì: database.py sẽ tự tạo DB rỗng khi init_db().
    """
    ensure_app_dirs()
    if DB_PATH.exists():
        return

    if OLD_DB_PATH.exists():
        shutil.copy2(str(OLD_DB_PATH), str(DB_PATH))
        return

    if BUNDLED_DB_PATH.exists():
        shutil.copy2(str(BUNDLED_DB_PATH), str(DB_PATH))
        return


def app_data_dir() -> Path:
    """Compatibility helper for mobile modules.

    Returns the canonical AN TU POS AppData directory without changing the
    existing desktop path constants or database layout.
    """
    ensure_app_dirs()
    return APP_DATA_DIR
