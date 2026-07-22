from __future__ import annotations

import importlib
import json
import platform
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.paths import APP_DATA_DIR, BACKUP_DIR, DATA_DIR, DB_PATH, LOG_DIR, ensure_app_dirs

REQUIRED_MODULES = [
    "PySide6",
    "openpyxl",
]


def check_imports() -> list[str]:
    problems: list[str] = []
    for name in REQUIRED_MODULES:
        try:
            importlib.import_module(name)
        except Exception as exc:
            problems.append(f"Thiếu hoặc lỗi thư viện {name}: {exc}")
    return problems


def check_database() -> list[str]:
    problems: list[str] = []
    try:
        ensure_app_dirs()
        conn = sqlite3.connect(str(DB_PATH))
        try:
            conn.execute("PRAGMA integrity_check")
            conn.execute("SELECT name FROM sqlite_master WHERE type='table' LIMIT 1")
        finally:
            conn.close()
    except Exception as exc:
        problems.append(f"Không mở/kiểm tra được database: {DB_PATH} | {exc}")
    return problems


def check_paths() -> list[str]:
    problems: list[str] = []
    for folder in [APP_DATA_DIR, DATA_DIR, BACKUP_DIR, LOG_DIR]:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            test = folder / ".write_test"
            test.write_text("ok", encoding="utf-8")
            test.unlink(missing_ok=True)
        except Exception as exc:
            problems.append(f"Không ghi được thư mục {folder}: {exc}")
    return problems


def main() -> int:
    problems = []
    problems.extend(check_imports())
    problems.extend(check_paths())
    problems.extend(check_database())

    report = {
        "app": "AN TU POS",
        "module": "Module 27",
        "python": sys.version,
        "platform": platform.platform(),
        "db_path": str(DB_PATH),
        "app_data_dir": str(APP_DATA_DIR),
        "ok": not problems,
        "problems": problems,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
