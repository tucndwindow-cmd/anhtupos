from __future__ import annotations

import json
import os
import platform
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from core.paths import (
    APP_DATA_DIR,
    BACKUP_DIR,
    BASE_DIR,
    DB_PATH,
    LOG_DIR,
    UPDATE_DIR,
    VERSION_FILE,
    ensure_app_dirs,
)
from core.backup_manager import get_db_stats, list_verified_backups, validate_sqlite_database


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _disk_info(path: Path) -> dict[str, int]:
    try:
        usage = shutil.disk_usage(path)
        return {
            "total": int(usage.total),
            "used": int(usage.used),
            "free": int(usage.free),
        }
    except Exception:
        return {"total": 0, "used": 0, "free": 0}


def database_health() -> dict[str, Any]:
    ensure_app_dirs()
    result: dict[str, Any] = {
        "exists": DB_PATH.exists(),
        "path": str(DB_PATH),
        "size": DB_PATH.stat().st_size if DB_PATH.exists() else 0,
        "valid": False,
        "message": "Database chưa tồn tại.",
        "journal_mode": "",
        "quick_check": "",
    }
    if not DB_PATH.exists():
        return result

    ok, message = validate_sqlite_database(DB_PATH)
    result["valid"] = ok
    result["message"] = message

    try:
        conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
        try:
            conn.execute("PRAGMA busy_timeout = 15000")
            quick = conn.execute("PRAGMA quick_check").fetchone()
            journal = conn.execute("PRAGMA journal_mode").fetchone()
            result["quick_check"] = str(quick[0] if quick else "")
            result["journal_mode"] = str(journal[0] if journal else "")
        finally:
            conn.close()
    except Exception as exc:
        result["valid"] = False
        result["message"] = f"Không mở được database: {exc}"
    return result


def update_health() -> dict[str, Any]:
    last_result = _read_json(UPDATE_DIR / "last_update_result.json", {}) or {}
    pending = _read_json(UPDATE_DIR / "pending_update.json", {}) or {}
    return {
        "last_result": last_result,
        "pending_update": pending,
        "pending_exists": (UPDATE_DIR / "pending_update.json").exists(),
        "updater_log_exists": (LOG_DIR / "updater.log").exists(),
    }


def build_diagnostic_report() -> dict[str, Any]:
    ensure_app_dirs()
    version = _read_json(VERSION_FILE, {}) or {}
    backups = list_verified_backups()
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "application": {
            "name": "AN TU POS",
            "version": version.get("version", "unknown"),
            "frozen": bool(getattr(sys, "frozen", False)),
            "base_dir": str(BASE_DIR),
            "app_data_dir": str(APP_DATA_DIR),
        },
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "database": {
            **database_health(),
            "stats": get_db_stats(DB_PATH),
        },
        "backup": {
            "folder": str(BACKUP_DIR),
            "count": len(backups),
            "latest": backups[0] if backups else None,
            "valid_count": sum(1 for x in backups if x.get("valid")),
        },
        "update": update_health(),
        "storage": _disk_info(APP_DATA_DIR),
        "logs": {
            "folder": str(LOG_DIR),
            "runtime_log": str(LOG_DIR / "antu_pos_runtime.log"),
            "updater_log": str(LOG_DIR / "updater.log"),
        },
    }


def export_diagnostic_report(target: str | Path | None = None) -> Path:
    ensure_app_dirs()
    if target:
        output = Path(target)
    else:
        output = LOG_DIR / f"diagnostic_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(build_diagnostic_report(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output


def startup_health_summary() -> dict[str, Any]:
    db = database_health()
    update = update_health()
    issues: list[str] = []

    if db["exists"] and not db["valid"]:
        issues.append("Database không vượt qua kiểm tra toàn vẹn.")
    if update["pending_exists"]:
        issues.append("Còn kế hoạch cập nhật chưa hoàn tất.")
    last = update.get("last_result") or {}
    if last and last.get("ok") is False:
        issues.append(f"Lần cập nhật gần nhất thất bại: {last.get('error', 'không rõ lỗi')}")

    return {
        "ok": not issues,
        "issues": issues,
        "database": db,
        "update": update,
    }


def export_support_bundle(target: str | Path | None = None, max_log_bytes: int = 2_000_000) -> Path:
    """Tạo gói hỗ trợ an toàn, không chứa database, license hoặc machine id."""
    import zipfile

    ensure_app_dirs()
    if target:
        output = Path(target)
    else:
        output = LOG_DIR / f"antu_pos_support_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)

    report = build_diagnostic_report()
    # Không để đường dẫn file license hoặc nội dung nhạy cảm lọt vào gói hỗ trợ.
    report["privacy"] = {
        "database_included": False,
        "license_included": False,
        "machine_id_included": False,
    }

    allowed_logs = [LOG_DIR / "antu_pos_runtime.log", LOG_DIR / "updater.log"]
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "diagnostic_report.json",
            json.dumps(report, ensure_ascii=False, indent=2),
        )
        for log_path in allowed_logs:
            if not log_path.exists() or not log_path.is_file():
                continue
            try:
                data = log_path.read_bytes()
                if len(data) > max_log_bytes:
                    data = data[-max_log_bytes:]
                archive.writestr(f"logs/{log_path.name}", data)
            except Exception:
                continue
        if VERSION_FILE.exists():
            archive.write(VERSION_FILE, "version.json")
    return output
