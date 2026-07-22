from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.backup_manager import create_verified_backup, list_verified_backups
from core.license_manager import get_license_status
from core.paths import APP_DATA_DIR, BACKUP_DIR, DB_PATH, LICENSE_DIR, LOG_DIR, UPDATE_DIR, ensure_app_dirs
from core.system_diagnostics import database_health
from services.print_service import list_windows_printers


@dataclass(frozen=True)
class DiagnosticItem:
    key: str
    title: str
    status: str
    summary: str
    detail: str = ""
    fix_action: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _write_test(folder: Path) -> tuple[bool, str]:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        fd, raw = tempfile.mkstemp(prefix="antu_diag_", suffix=".tmp", dir=str(folder))
        os.close(fd)
        path = Path(raw)
        path.write_text("ok", encoding="utf-8")
        path.unlink(missing_ok=True)
        return True, "Có quyền ghi dữ liệu."
    except Exception as exc:
        return False, f"Không thể ghi vào {folder}: {exc}"


def _latest_backup_item() -> DiagnosticItem:
    backups = list_verified_backups()
    valid = [item for item in backups if item.get("valid")]
    if not valid:
        return DiagnosticItem(
            "backup", "Sao lưu dữ liệu", "warning",
            "Chưa có bản sao lưu hợp lệ.",
            "Hãy tạo một backup trước khi sử dụng lâu dài hoặc cập nhật phần mềm.",
            "create_backup",
        )
    latest = valid[0]
    created = latest.get("created_at") or latest.get("mtime") or "Không rõ"
    return DiagnosticItem(
        "backup", "Sao lưu dữ liệu", "ok",
        f"Có {len(valid)} bản sao lưu hợp lệ.",
        f"Bản gần nhất: {created}",
    )


def _license_item() -> DiagnosticItem:
    status = get_license_status()
    if not status.valid:
        return DiagnosticItem("license", "Bản quyền", "error", status.reason, "Mở màn hình kích hoạt để nhập key hợp lệ.")
    if status.plan == "LIFETIME":
        summary = "License vĩnh viễn đang hợp lệ."
    elif status.days_remaining is not None:
        summary = f"License còn {status.days_remaining} ngày."
    else:
        summary = "License đang hợp lệ."
    return DiagnosticItem("license", "Bản quyền", "ok", summary, f"Gói: {status.plan or 'Không rõ'}")


def _update_item() -> DiagnosticItem:
    config_path = Path(__file__).resolve().parents[1] / "update_config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    except Exception as exc:
        return DiagnosticItem("update", "Cập nhật", "error", "update_config.json không hợp lệ.", str(exc))
    pending = UPDATE_DIR / "pending_update.json"
    if pending.exists():
        try:
            json.loads(pending.read_text(encoding="utf-8"))
        except Exception:
            return DiagnosticItem(
                "update", "Cập nhật", "warning",
                "Có trạng thái cập nhật tạm bị hỏng.",
                str(pending), "clear_invalid_update_state",
            )
    if not config.get("enabled"):
        return DiagnosticItem("update", "Cập nhật", "info", "Tự động cập nhật đang tắt.", "Có thể tải bộ cài thủ công từ trang cập nhật.")
    if not str(config.get("manifest_url") or "").strip():
        return DiagnosticItem("update", "Cập nhật", "warning", "Thiếu manifest_url cho cập nhật tự động.")
    return DiagnosticItem("update", "Cập nhật", "ok", "Cấu hình cập nhật tự động hợp lệ.")


def run_self_diagnostics() -> dict[str, Any]:
    ensure_app_dirs()
    items: list[DiagnosticItem] = []

    db = database_health()
    if db.get("valid"):
        items.append(DiagnosticItem(
            "database", "Cơ sở dữ liệu", "ok",
            "Database vượt qua kiểm tra toàn vẹn.",
            f"Quick check: {db.get('quick_check')}; dung lượng: {int(db.get('size', 0))/1024/1024:.2f} MB",
        ))
    else:
        items.append(DiagnosticItem("database", "Cơ sở dữ liệu", "error", str(db.get("message") or "Database lỗi.")))

    writable, message = _write_test(APP_DATA_DIR)
    items.append(DiagnosticItem(
        "storage", "Quyền ghi dữ liệu", "ok" if writable else "error",
        message,
        str(APP_DATA_DIR),
        None if writable else "create_directories",
    ))

    items.append(_latest_backup_item())
    items.append(_license_item())
    items.append(_update_item())

    try:
        printers = list_windows_printers()
        if printers:
            items.append(DiagnosticItem("printer", "Máy in", "ok", f"Phát hiện {len(printers)} máy in Windows.", ", ".join(printers[:5])))
        else:
            items.append(DiagnosticItem("printer", "Máy in", "info", "Chưa phát hiện máy in Windows.", "Phần mềm vẫn có thể xem trước hóa đơn PNG."))
    except Exception as exc:
        items.append(DiagnosticItem("printer", "Máy in", "warning", "Không đọc được danh sách máy in.", str(exc)))

    severity = {"ok": 0, "info": 0, "warning": 1, "error": 2}
    max_level = max((severity.get(item.status, 2) for item in items), default=0)
    overall = "error" if max_level == 2 else "warning" if max_level == 1 else "ok"
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "overall": overall,
        "items": [item.to_dict() for item in items],
    }


def apply_safe_fix(action: str) -> str:
    ensure_app_dirs()
    if action == "create_backup":
        return f"Đã tạo backup hợp lệ: {create_verified_backup('diagnostic_fix')}"
    if action == "create_directories":
        ensure_app_dirs()
        ok, message = _write_test(APP_DATA_DIR)
        if not ok:
            raise RuntimeError(message)
        return "Đã tạo lại thư mục dữ liệu và xác nhận quyền ghi."
    if action == "clear_invalid_update_state":
        pending = UPDATE_DIR / "pending_update.json"
        if not pending.exists():
            return "Không còn trạng thái cập nhật tạm cần xóa."
        try:
            json.loads(pending.read_text(encoding="utf-8"))
            raise RuntimeError("Trạng thái cập nhật vẫn hợp lệ; không được phép tự động xóa.")
        except json.JSONDecodeError:
            pending.unlink(missing_ok=True)
            return "Đã xóa trạng thái cập nhật tạm bị hỏng."
    raise ValueError(f"Tác vụ sửa tự động không được hỗ trợ: {action}")
