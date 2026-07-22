from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VERSION = "3.1.6"
EXPECTED_MODULE = "Module147"


def check(name: str, condition: bool, detail: str = "") -> None:
    if not condition:
        raise AssertionError(f"{name}: {detail or 'không đạt'}")
    print(f"[PASS] {name}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def scan_private_material() -> None:
    bad_names = {"private_key.pem", "id_rsa", "id_ed25519"}
    found_names: list[str] = []
    found_pem: list[str] = []
    pem_begin = "-----BEGIN " + "PRIVATE KEY-----"
    rsa_pem_begin = "-----BEGIN RSA " + "PRIVATE KEY-----"
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in {".venv", "build", "dist", "release", "__pycache__"} for part in rel.parts):
            continue
        if path.name.lower() in bad_names:
            found_names.append(str(rel))
        if path.suffix.lower() in {".py", ".json", ".txt", ".iss", ".bat", ".pem"}:
            text = read(path)
            if pem_begin in text or rsa_pem_begin in text:
                found_pem.append(str(rel))
    check("Không đóng gói file private key", not found_names, repr(found_names))
    check("Không có khối PEM private key trong source", not found_pem, repr(found_pem))


def validate_sample_db() -> None:
    db = ROOT / "antu_pos.db"
    check("Có database mẫu", db.exists())
    conn = sqlite3.connect(str(db))
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        check("Database mẫu integrity_check", integrity == "ok", str(integrity))
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        check("Database mẫu có schema", bool(tables))
        # Không cho phép đóng gói license đang kích hoạt trong DB mẫu nếu có bảng settings.
        if "settings" in tables:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(settings)")}
            if {"key", "value"}.issubset(cols):
                rows = conn.execute("SELECT key, value FROM settings WHERE lower(key) LIKE '%license%'").fetchall()
                suspicious = [(k, v) for k, v in rows if v and str(v).strip() not in {"", "null", "None"}]
                check("Database mẫu không chứa license kích hoạt", not suspicious, repr(suspicious[:3]))
    finally:
        conn.close()


def main() -> int:
    info = json.loads(read(ROOT / "version.json"))
    check("Version 3.1.6", info.get("version") == EXPECTED_VERSION)
    check("Module147 metadata", info.get("module") == EXPECTED_MODULE)

    required = [
        "main.py", "database.py", "license.py", "ANTU_POS.spec",
        "build_release.bat", "build_installer.bat", "build_final_release.bat",
        "installer/ANTU_POS_Setup.iss", "assets/app_icon.ico",
        "core/data_protection.py", "core/backup_manager.py",
    ]
    for rel in required:
        check(f"Có {rel}", (ROOT / rel).exists())

    expected_setup = f"ANTU_POS_Setup_v{EXPECTED_VERSION}.exe"
    expected_update = f"ANTU_POS_Professional_v{EXPECTED_VERSION}_Update.zip"
    check("build_installer đồng bộ setup", expected_setup in read(ROOT / "build_installer.bat"))
    check("build_final_release đồng bộ setup", expected_setup in read(ROOT / "build_final_release.bat"))
    check("build_release đồng bộ update", expected_update in read(ROOT / "build_release.bat"))

    iss = read(ROOT / "installer/ANTU_POS_Setup.iss")
    for token in [
        f'#define MyAppVersion "{EXPECTED_VERSION}"',
        f"OutputBaseFilename=ANTU_POS_Setup_v{EXPECTED_VERSION}",
        "UsePreviousAppDir=yes",
        "PrivilegesRequired=admin",
        "{localappdata}\\AN TU POS",
    ]:
        check(f"Installer có {token}", token in iss)
    check("Installer không xóa AppData", "[UninstallDelete]" in iss and "AN TU POS" not in iss.split("[UninstallDelete]",1)[1].replace("; Không xóa dữ liệu bán hàng trong %LOCALAPPDATA%\\AN TU POS.",""))

    spec = read(ROOT / "ANTU_POS.spec")
    check("PyInstaller chứa version.json", "('version.json', '.')" in spec)
    check("PyInstaller chứa public assets", "('assets', 'assets')" in spec)
    check("PyInstaller không chứa private key", "private_key.pem" not in spec)

    title = read(ROOT / "ui/main_window.py")
    check("Tiêu đề cửa sổ lấy version động", "get_current_version().get('version'" in title)

    scan_private_material()
    validate_sample_db()

    print("=== MODULE146 FINAL RELEASE VALIDATION PASS ===")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[FAIL] {exc}")
        raise
