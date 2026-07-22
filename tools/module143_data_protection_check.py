from __future__ import annotations

import os
import sys
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    import core.backup_manager as bm

    assert bm._parse_backup_interval('5m').total_seconds() == 300
    assert bm._parse_backup_interval('10m').total_seconds() == 600
    assert bm._parse_backup_interval('1h').total_seconds() == 3600

    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / 'test.db'
        conn = sqlite3.connect(db)
        conn.executescript('''
        CREATE TABLE products(id INTEGER PRIMARY KEY);
        CREATE TABLE sales(id INTEGER PRIMARY KEY);
        CREATE TABLE sale_items(id INTEGER PRIMARY KEY);
        CREATE TABLE settings(id INTEGER PRIMARY KEY);
        ''')
        conn.commit(); conn.close()
        ok, msg = bm.validate_sqlite_database(db)
        assert ok, msg

    source = Path('database.py').read_text(encoding='utf-8')
    assert 'PRAGMA journal_mode = WAL' in source
    assert 'PRAGMA synchronous = FULL' in source
    app = Path('core/app.py').read_text(encoding='utf-8')
    assert 'backup_after_unclean_shutdown' in app
    mw = Path('ui/main_window.py').read_text(encoding='utf-8')
    assert 'periodic_backup_tick' in mw
    assert 'record_sale_and_backup_if_due' in mw
    assert Path('core/data_protection.py').exists()
    print('MODULE143 DATA PROTECTION: PASS')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
