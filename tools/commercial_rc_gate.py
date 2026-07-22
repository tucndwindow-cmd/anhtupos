from __future__ import annotations

import compileall
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INFO = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
VERSION = INFO.get("version", "")
MODULE = INFO.get("module", "")


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"[OK] {message}")


def check_source_compile() -> None:
    if not compileall.compile_dir(ROOT, quiet=1, force=True):
        fail("Mã nguồn Python không biên dịch được")
    ok("Biên dịch toàn bộ mã nguồn")


def check_clean_seed_database() -> None:
    db = ROOT / "antu_pos.db"
    if not db.exists():
        fail("Thiếu database mẫu antu_pos.db")
    with sqlite3.connect(db) as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if str(integrity).lower() != "ok":
            fail(f"Database mẫu lỗi: {integrity}")
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for required in {"products", "sales", "sale_items", "users", "settings"}:
            if required not in tables:
                fail(f"Database mẫu thiếu bảng {required}")
        forbidden_data = {
            "products": 0,
            "sales": 0,
            "sale_items": 0,
        }
        for table, allowed in forbidden_data.items():
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if count > allowed:
                fail(f"Database phát hành còn dữ liệu thử trong {table}: {count} dòng")
        if "users" in tables:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count != 1:
                fail(f"Database mẫu phải có đúng 1 tài khoản quản trị mặc định, hiện có {count}")
    ok("Database mẫu sạch và toàn vẹn")


def check_no_private_runtime_files() -> None:
    forbidden_names = {"license.key", "machine.id", "antu_pos_runtime.log", "activity.log"}
    hits = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if any(part in {".venv", "build", "dist", "release"} for part in p.parts):
            continue
        if p.name.lower() in forbidden_names:
            hits.append(str(p.relative_to(ROOT)))
    if hits:
        fail("Còn file riêng tư/runtime trong mã phát hành: " + ", ".join(hits))
    ok("Không đóng gói license, machine ID hoặc log runtime")


def check_release_identity() -> None:
    expected = {
        "version.json": VERSION,
        "build_release.bat": VERSION,
        "build_installer.bat": VERSION,
        "verify_release.bat": VERSION,
        "installer/ANTU_POS_Setup.iss": VERSION,
    }
    for rel, token in expected.items():
        p = ROOT / rel
        if not p.exists():
            fail(f"Thiếu {rel}")
        if token not in p.read_text(encoding="utf-8", errors="ignore"):
            fail(f"{rel} chưa đồng bộ version {token}")
    ok(f"Nhận diện phát hành đồng bộ {MODULE} / v{VERSION}")


def run_critical_tests() -> None:
    tests = [
        "business_smoke_test.py",
        "financial_reconciliation_test.py",
        "permissions_audit_smoke_test.py",
        "receipt_print_smoke_test.py",
        "auth_security_check.py",
        "backup_restore_hardening_check.py",
        "data_layout_migration_check.py",
        "brand_icon_check.py",
        "ui_table_regression_check.py",
        "ui_text_geometry_check.py",
        "installer_data_protection_check.py",
        "windows_install_path_check.py",
    ]
    for name in tests:
        path = ROOT / "tools" / name
        if not path.exists():
            fail(f"Thiếu tools/{name}")
        print(f"\n--- RUN {name} ---")
        result = subprocess.run([sys.executable, str(path)], cwd=ROOT)
        if result.returncode != 0:
            fail(f"{name} thất bại ({result.returncode})")
        ok(name)


def main() -> None:
    print(f"=== AN TU POS COMMERCIAL RC GATE - {MODULE} / v{VERSION} ===")
    check_source_compile()
    check_clean_seed_database()
    check_no_private_runtime_files()
    check_release_identity()
    run_critical_tests()
    print("\n=== COMMERCIAL RELEASE CANDIDATE GATE PASS ===")


if __name__ == "__main__":
    main()
