from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from core.paths import BACKUP_DIR, DB_PATH, ensure_app_dirs, safe_backup_database

BACKUP_KEEP_DEFAULT = 30
BACKUP_RETENTION = {
    'auto': 40,
    'auto_sales': 40,
    'after_unclean_shutdown': 10,
    'manual': 20,
    'before_restore': 10,
    'before_update': 10,
    'before_migration': 10,
    'other': 10,
}


def _now_stamp() -> str:
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def _meta_path(db_path: Path) -> Path:
    return db_path.with_suffix(db_path.suffix + '.json')


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open('rb') as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def validate_sqlite_database(path: str | Path) -> tuple[bool, str]:
    """Kiểm tra file backup là SQLite hợp lệ và có các bảng nghiệp vụ tối thiểu."""
    p = Path(path)
    if not p.exists():
        return False, 'File không tồn tại.'
    if p.stat().st_size <= 0:
        return False, 'File rỗng.'
    try:
        conn = sqlite3.connect(f'file:{p.as_posix()}?mode=ro', uri=True)
        try:
            row = conn.execute('PRAGMA integrity_check').fetchone()
            result = row[0] if row else ''
            if str(result).lower() != 'ok':
                return False, f'Integrity check lỗi: {result}'
            required = {'products', 'sales', 'sale_items', 'settings'}
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            missing = sorted(required - tables)
            if missing:
                return False, 'Thiếu bảng dữ liệu bắt buộc: ' + ', '.join(missing)
            return True, 'OK'
        finally:
            conn.close()
    except Exception as exc:
        return False, f'Không đọc được database: {exc}'


def get_db_stats(path: str | Path = DB_PATH) -> dict[str, Any]:
    p = Path(path)
    stats: dict[str, Any] = {'path': str(p), 'exists': p.exists(), 'size': p.stat().st_size if p.exists() else 0}
    if not p.exists():
        return stats
    try:
        conn = sqlite3.connect(f'file:{p.as_posix()}?mode=ro', uri=True)
        try:
            try:
                stats['user_version'] = int(conn.execute('PRAGMA user_version').fetchone()[0])
            except Exception:
                stats['user_version'] = None
            for table in ['products', 'sales', 'sale_items', 'customers', 'suppliers', 'purchase_orders']:
                try:
                    stats[table] = int(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0])
                except Exception:
                    stats[table] = None
        finally:
            conn.close()
    except Exception:
        pass
    return stats


def read_backup_metadata(backup_path: str | Path) -> dict[str, Any]:
    path = _meta_path(Path(backup_path))
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def verify_backup_checksum(backup_path: str | Path) -> tuple[bool, str]:
    backup = Path(backup_path)
    meta = read_backup_metadata(backup)
    expected = str(meta.get('sha256') or '').strip().lower()
    if not expected:
        return True, 'Không có checksum cũ; database vẫn được kiểm tra integrity.'
    actual = sha256_file(backup).lower()
    if actual != expected:
        return False, 'SHA256 không khớp metadata; file có thể đã bị thay đổi hoặc hỏng.'
    return True, 'OK'


def write_backup_metadata(backup_path: str | Path, reason: str, source_path: str | Path = DB_PATH) -> str:
    backup = Path(backup_path)
    valid, validation_message = validate_sqlite_database(backup)
    meta = {
        'format_version': 2,
        'app': 'AN TU POS',
        'type': 'database_backup',
        'reason': reason,
        'created_at': datetime.now().isoformat(timespec='seconds'),
        'source_path': str(source_path),
        'backup_path': str(backup),
        'size_bytes': backup.stat().st_size if backup.exists() else 0,
        'sha256': sha256_file(backup) if backup.exists() else '',
        'valid': valid,
        'validation_message': validation_message,
        'stats': get_db_stats(backup),
    }
    path = _meta_path(backup)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(str(tmp), str(path))
    return str(path)


def create_verified_backup(reason: str = 'manual', target_path: str | None = None) -> str:
    """Tạo backup bằng SQLite backup API, kiểm tra integrity và ghi SHA256 metadata."""
    ensure_app_dirs()
    if target_path:
        if not DB_PATH.exists():
            raise FileNotFoundError('Không tìm thấy file dữ liệu antu_pos.db')
        target = Path(target_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + '.tmp')
        tmp.unlink(missing_ok=True)
        src = sqlite3.connect(str(DB_PATH))
        dst = sqlite3.connect(str(tmp))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        ok, msg = validate_sqlite_database(tmp)
        if not ok:
            tmp.unlink(missing_ok=True)
            raise RuntimeError('Backup vừa tạo không hợp lệ: ' + msg)
        os.replace(str(tmp), str(target))
        backup_path = str(target)
    else:
        backup_path = safe_backup_database(reason)
        if not backup_path:
            raise FileNotFoundError('Không tìm thấy file dữ liệu antu_pos.db')

    ok, msg = validate_sqlite_database(backup_path)
    if not ok:
        raise RuntimeError('Backup vừa tạo không hợp lệ: ' + msg)
    write_backup_metadata(backup_path, reason)
    checksum_ok, checksum_msg = verify_backup_checksum(backup_path)
    if not checksum_ok:
        raise RuntimeError('Backup vừa tạo không vượt qua kiểm tra SHA256: ' + checksum_msg)
    return backup_path


def restore_verified_backup(source_path: str | Path) -> str:
    """Khôi phục an toàn, xác minh SHA256, thay thế atomic và tự rollback khi hậu kiểm thất bại."""
    source = Path(source_path)
    ok, msg = validate_sqlite_database(source)
    if not ok:
        raise RuntimeError('File backup không hợp lệ, đã hủy khôi phục. ' + msg)
    checksum_ok, checksum_msg = verify_backup_checksum(source)
    if not checksum_ok:
        raise RuntimeError('File backup không vượt qua kiểm tra SHA256, đã hủy khôi phục. ' + checksum_msg)

    safety_backup = create_verified_backup('before_restore') if DB_PATH.exists() else ''
    tmp = DB_PATH.with_suffix('.db.restore_tmp')
    failed_copy = DB_PATH.with_suffix('.db.restore_failed')
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp.unlink(missing_ok=True)
    failed_copy.unlink(missing_ok=True)
    shutil.copy2(str(source), str(tmp))

    ok2, msg2 = validate_sqlite_database(tmp)
    if not ok2:
        tmp.unlink(missing_ok=True)
        raise RuntimeError('File tạm sau khi copy không hợp lệ, đã hủy khôi phục. ' + msg2)
    if sha256_file(tmp) != sha256_file(source):
        tmp.unlink(missing_ok=True)
        raise RuntimeError('Checksum file tạm không khớp nguồn, đã hủy khôi phục.')

    try:
        os.replace(str(tmp), str(DB_PATH))
        ok3, msg3 = validate_sqlite_database(DB_PATH)
        if not ok3:
            raise RuntimeError('Database sau thay thế không hợp lệ: ' + msg3)
        if sha256_file(DB_PATH) != sha256_file(source):
            raise RuntimeError('Checksum database sau thay thế không khớp nguồn.')
        write_backup_metadata(DB_PATH, 'restored_from_backup', source)
        return safety_backup
    except Exception as exc:
        try:
            if DB_PATH.exists():
                os.replace(str(DB_PATH), str(failed_copy))
            if safety_backup and Path(safety_backup).exists():
                shutil.copy2(str(safety_backup), str(tmp))
                rollback_ok, rollback_msg = validate_sqlite_database(tmp)
                if not rollback_ok:
                    raise RuntimeError('Rollback backup không hợp lệ: ' + rollback_msg)
                os.replace(str(tmp), str(DB_PATH))
        except Exception as rollback_exc:
            raise RuntimeError(f'Khôi phục thất bại và rollback cũng thất bại: {rollback_exc}') from exc
        raise RuntimeError(f'Khôi phục thất bại; dữ liệu cũ đã được rollback an toàn. Chi tiết: {exc}') from exc
    finally:
        tmp.unlink(missing_ok=True)


def _reason_group(reason: str, filename: str = '') -> str:
    value = (reason or '').strip().lower()
    name = filename.lower()
    for key in ('after_unclean_shutdown', 'auto_sales', 'before_restore', 'before_update', 'before_migration', 'manual', 'auto'):
        if value.startswith(key) or f'backup_{key}_' in name:
            return key
    return 'other'


def list_verified_backups() -> list[dict[str, Any]]:
    ensure_app_dirs()
    rows: list[dict[str, Any]] = []
    for p in sorted(BACKUP_DIR.glob('*.db'), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        meta = read_backup_metadata(p)
        ok, msg = validate_sqlite_database(p)
        checksum_ok, checksum_msg = verify_backup_checksum(p)
        fully_valid = ok and checksum_ok
        rows.append({
            'name': p.name,
            'path': str(p),
            'size': st.st_size,
            'modified': datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
            'valid': fully_valid,
            'status': 'Hợp lệ' if fully_valid else 'Lỗi',
            'message': msg if not ok else checksum_msg,
            'reason': meta.get('reason', ''),
            'sha256': meta.get('sha256', ''),
            'group': _reason_group(str(meta.get('reason', '')), p.name),
        })
    return rows


def prune_old_backups(keep: int = BACKUP_KEEP_DEFAULT) -> int:
    """Dọn backup theo từng nhóm để không xóa sạch backup quan trọng trước restore/update."""
    ensure_app_dirs()
    fallback_keep = max(int(keep or BACKUP_KEEP_DEFAULT), 5)
    groups: dict[str, list[Path]] = {key: [] for key in BACKUP_RETENTION}
    for p in BACKUP_DIR.glob('*.db'):
        meta = read_backup_metadata(p)
        group = _reason_group(str(meta.get('reason', '')), p.name)
        groups.setdefault(group, []).append(p)

    removed = 0
    for group, files in groups.items():
        files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        group_keep = BACKUP_RETENTION.get(group, fallback_keep)
        if group == 'auto':
            group_keep = max(group_keep, fallback_keep)
        for p in files[group_keep:]:
            try:
                _meta_path(p).unlink(missing_ok=True)
                p.unlink(missing_ok=True)
                removed += 1
            except Exception:
                pass
    return removed


def _parse_backup_interval(interval_text: str = '10m') -> timedelta:
    value = str(interval_text or '10m').strip().lower()
    try:
        if value.endswith('m'):
            minutes = min(max(int(value[:-1] or 10), 5), 24 * 60)
            return timedelta(minutes=minutes)
        if value.endswith('h'):
            hours = min(max(int(value[:-1] or 3), 1), 168)
            return timedelta(hours=hours)
        minutes = min(max(int(value), 5), 24 * 60)
        return timedelta(minutes=minutes)
    except Exception:
        return timedelta(minutes=10)


def should_auto_backup(interval_text: str = '10m') -> bool:
    ensure_app_dirs()
    interval = _parse_backup_interval(interval_text)
    latest = None
    for pattern in ('backup_auto_*.db', 'backup_auto_sales_*.db'):
        for p in BACKUP_DIR.glob(pattern):
            if latest is None or p.stat().st_mtime > latest.stat().st_mtime:
                latest = p
    if latest is None:
        return True
    last = datetime.fromtimestamp(latest.stat().st_mtime)
    return datetime.now() - last >= interval

def run_auto_backup_if_due(enabled: bool = True, interval_text: str = '10m') -> str | None:
    if not enabled or not should_auto_backup(interval_text):
        return None
    path = create_verified_backup('auto')
    prune_old_backups()
    return path
