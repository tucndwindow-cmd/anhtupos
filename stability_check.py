from __future__ import annotations

import compileall
import json
import os
import socket
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check_python() -> tuple[bool, str]:
    ok = sys.version_info >= (3, 10)
    return ok, sys.version.split()[0]


def check_compile() -> tuple[bool, str]:
    ok = compileall.compile_dir(str(ROOT), quiet=1, force=True)
    return ok, "compileall"


def check_database() -> tuple[bool, str]:
    from database import DB_PATH, init_db
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        return quick == "ok" and not fk, f"quick_check={quick}; foreign_key_errors={len(fk)}"
    finally:
        conn.close()


def check_mobile_imports() -> tuple[bool, str]:
    # Kiểm tra cấu trúc và cú pháp mà không ép môi trường kiểm tra phải có PySide6.
    required = [
        ROOT / "mobile_server" / "app.py",
        ROOT / "mobile_server" / "pairing.py",
        ROOT / "mobile_server" / "device_manager.py",
        ROOT / "mobile_app" / "lib" / "main.dart",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    return not missing, "mobile files present" if not missing else f"missing={missing}"


def check_port() -> tuple[bool, str]:
    from mobile_server.security import load_config
    cfg = load_config()
    port = int(cfg.get("port", 8765))
    sock = socket.socket()
    try:
        sock.settimeout(0.5)
        used = sock.connect_ex(("127.0.0.1", port)) == 0
        return True, f"port={port}; {'server_running' if used else 'available'}"
    finally:
        sock.close()


def main() -> int:
    checks = {
        "python": check_python,
        "compile": check_compile,
        "database": check_database,
        "mobile_imports": check_mobile_imports,
        "mobile_port": check_port,
    }
    results = {}
    failed = False
    for name, fn in checks.items():
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        results[name] = {"ok": ok, "detail": detail}
        failed |= not ok
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {detail}")
    (ROOT / "STABILITY_REPORT.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
