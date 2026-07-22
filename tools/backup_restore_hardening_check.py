from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.backup_manager as bm


def make_db(path: Path, marker: str) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript('''
        CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE sales(id INTEGER PRIMARY KEY, code TEXT);
        CREATE TABLE sale_items(id INTEGER PRIMARY KEY, sale_id INTEGER);
        CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
        ''')
        conn.execute('INSERT INTO settings(key,value) VALUES(?,?)', ('marker', marker))
        conn.commit()
    finally:
        conn.close()


def marker(path: Path) -> str:
    conn = sqlite3.connect(path)
    try:
        return str(conn.execute("SELECT value FROM settings WHERE key='marker'").fetchone()[0])
    finally:
        conn.close()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix='antu_pos_backup_check_') as tmpdir:
        root = Path(tmpdir)
        data_dir = root / 'data'
        backup_dir = root / 'backups'
        data_dir.mkdir(); backup_dir.mkdir()
        live = data_dir / 'antu_pos.db'
        source = backup_dir / 'backup_manual_test.db'
        make_db(live, 'LIVE_OLD')
        make_db(source, 'BACKUP_NEW')

        old_db, old_backup = bm.DB_PATH, bm.BACKUP_DIR
        old_ensure, old_safe = bm.ensure_app_dirs, bm.safe_backup_database
        try:
            bm.DB_PATH = live
            bm.BACKUP_DIR = backup_dir
            bm.ensure_app_dirs = lambda: (data_dir.mkdir(exist_ok=True), backup_dir.mkdir(exist_ok=True))

            def safe_backup(reason: str):
                target = backup_dir / f'backup_{reason}_test.db'
                src = sqlite3.connect(live)
                dst = sqlite3.connect(target)
                try:
                    src.backup(dst)
                finally:
                    dst.close(); src.close()
                return str(target)

            bm.safe_backup_database = safe_backup
            bm.write_backup_metadata(source, 'manual')
            meta = json.loads((source.with_suffix('.db.json')).read_text(encoding='utf-8'))
            assert len(meta.get('sha256', '')) == 64, 'Thiếu SHA256 metadata'
            assert bm.verify_backup_checksum(source)[0], 'Checksum backup hợp lệ bị từ chối'

            safety = bm.restore_verified_backup(source)
            assert safety and Path(safety).exists(), 'Không tạo safety backup trước restore'
            assert marker(live) == 'BACKUP_NEW', 'Restore không thay dữ liệu mới'
            assert marker(Path(safety)) == 'LIVE_OLD', 'Safety backup không chứa dữ liệu cũ'

            source.write_bytes(source.read_bytes() + b'changed')
            checksum_ok, _ = bm.verify_backup_checksum(source)
            assert not checksum_ok, 'Không phát hiện backup bị thay đổi sau khi ghi metadata'
            try:
                bm.restore_verified_backup(source)
                raise AssertionError('Restore vẫn chấp nhận backup sai checksum')
            except RuntimeError as exc:
                assert 'SHA256' in str(exc), str(exc)

            # Retention theo nhóm: tạo 35 auto, 12 before_restore; phải giữ tối thiểu 30 và 10.
            for i in range(35):
                p = backup_dir / f'backup_auto_{i:02d}.db'
                shutil.copy2(live, p)
                bm.write_backup_metadata(p, 'auto')
            for i in range(12):
                p = backup_dir / f'backup_before_restore_{i:02d}.db'
                shutil.copy2(live, p)
                bm.write_backup_metadata(p, 'before_restore')
            bm.prune_old_backups()
            assert len(list(backup_dir.glob('backup_auto_*.db'))) >= 30
            assert len(list(backup_dir.glob('backup_before_restore_*.db'))) >= 10
        finally:
            bm.DB_PATH, bm.BACKUP_DIR = old_db, old_backup
            bm.ensure_app_dirs, bm.safe_backup_database = old_ensure, old_safe

    print('=== COMMERCIAL RELEASE CANDIDATE CHECK PASS ===')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
