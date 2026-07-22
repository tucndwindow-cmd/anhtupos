from __future__ import annotations

import compileall
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_INFO = json.loads((ROOT / 'version.json').read_text(encoding='utf-8'))
VERSION = VERSION_INFO.get('version', '')
MODULE = VERSION_INFO.get('module', '')

CHECKS = [
    'release_check.py',
    'business_smoke_test.py',
    'financial_reconciliation_test.py',
    'permissions_audit_smoke_test.py',
    'performance_paging_smoke_test.py',
    'large_data_stress_test.py',
    'update_safety_check.py',
    'update_smoke_test.py',
    'resumable_update_smoke_test.py',
    'update_server_smoke_test.py',
    'diagnostics_safety_check.py',
    'diagnostics_smoke_test.py',
    'installer_release_check.py',
    'windows_installer_rc_check.py',
    'receipt_print_smoke_test.py',
    'final_acceptance_check.py',
    'production_release_check.py',
]


def fail(message: str) -> None:
    print(f'[FAIL] {message}')
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f'[OK] {message}')


def check_compile() -> None:
    if not compileall.compile_dir(ROOT, quiet=1, force=True):
        fail('Compile Python thất bại')
    ok('Compile toàn bộ mã nguồn')


def check_database_integrity() -> None:
    db_path = ROOT / 'antu_pos.db'
    if not db_path.exists():
        fail('Thiếu database mẫu antu_pos.db')
    with sqlite3.connect(db_path) as conn:
        result = conn.execute('PRAGMA integrity_check').fetchone()[0]
        if str(result).lower() != 'ok':
            fail(f'Database mẫu không toàn vẹn: {result}')
        fk_rows = conn.execute('PRAGMA foreign_key_check').fetchall()
        if fk_rows:
            fail(f'Database mẫu có lỗi khóa ngoại: {len(fk_rows)} dòng')
    ok('Database integrity và foreign key check')


def check_release_metadata() -> None:
    if not MODULE.startswith('Module'):
        fail(f'Module không hợp lệ: {MODULE}')
    required = [
        ROOT / 'version.json', ROOT / 'update_config.json',
        ROOT / 'build_release.bat', ROOT / 'build_installer.bat',
        ROOT / 'installer' / 'ANTU_POS_Setup.iss',
    ]
    for path in required:
        if not path.exists():
            fail(f'Thiếu file phát hành: {path.relative_to(ROOT)}')
        text = path.read_text(encoding='utf-8', errors='ignore')
        if path.name != 'update_config.json' and VERSION not in text:
            fail(f'{path.relative_to(ROOT)} chưa đồng bộ version {VERSION}')
    ok(f'Metadata phát hành đồng bộ {MODULE} / v{VERSION}')


def run_checks() -> None:
    for name in CHECKS:
        path = ROOT / 'tools' / name
        if not path.exists():
            fail(f'Thiếu tools/{name}')
        print(f'\n--- RUN {name} ---')
        result = subprocess.run([sys.executable, str(path)], cwd=ROOT)
        if result.returncode != 0:
            fail(f'{name} thất bại với mã {result.returncode}')
        ok(name)


def main() -> None:
    print(f'=== AN TU POS PRODUCTION FULL SYSTEM AUDIT - {MODULE} / v{VERSION} ===')
    check_compile()
    check_database_integrity()
    check_release_metadata()
    run_checks()
    print('\n=== PRODUCTION FULL SYSTEM AUDIT PASS ===')


if __name__ == '__main__':
    main()
