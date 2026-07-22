from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.paths import DB_PATH, ensure_app_dirs
from core.backup_manager import validate_sqlite_database, get_db_stats


def main() -> int:
    ensure_app_dirs()
    if not Path(DB_PATH).exists():
        print("=== PRODUCTION HEALTH CHECK PASS ===")
        print("Database chưa tồn tại; lần chạy đầu sẽ khởi tạo.")
        return 0

    ok, msg = validate_sqlite_database(DB_PATH)
    if not ok:
        print("=== PRODUCTION HEALTH CHECK FAILED ===")
        print(msg)
        return 1

    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    try:
        conn.execute("PRAGMA busy_timeout = 15000")
        quick = conn.execute("PRAGMA quick_check").fetchone()
        journal = conn.execute("PRAGMA journal_mode").fetchone()
        foreign = conn.execute("PRAGMA foreign_keys").fetchone()
    finally:
        conn.close()

    if not quick or str(quick[0]).lower() != "ok":
        print("=== PRODUCTION HEALTH CHECK FAILED ===")
        print("SQLite quick_check:", quick)
        return 1

    print("=== PRODUCTION HEALTH CHECK PASS ===")
    print("journal_mode:", journal[0] if journal else "")
    print("foreign_keys_on_connection:", foreign[0] if foreign else 0)
    print(json.dumps(get_db_stats(DB_PATH), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
