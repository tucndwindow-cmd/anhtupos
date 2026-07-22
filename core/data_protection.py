from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.backup_manager import create_verified_backup, prune_old_backups, run_auto_backup_if_due
from core.paths import DATA_DIR, ensure_app_dirs

STATE_FILE = DATA_DIR / "data_protection_state.json"
_LOCK = threading.RLock()
DEFAULT_SALES_INTERVAL = 20


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_state() -> dict[str, Any]:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_state(state: dict[str, Any]) -> None:
    ensure_app_dirs()
    tmp = STATE_FILE.with_suffix(STATE_FILE.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def record_sale_and_backup_if_due(enabled: bool = True, every_sales: int = DEFAULT_SALES_INTERVAL) -> str | None:
    """Đếm hóa đơn đã hoàn tất và tạo snapshot sau mỗi N hóa đơn.

    Hàm được gọi sau khi giao dịch bán hàng đã commit thành công. Lỗi backup
    không được phép làm hỏng hóa đơn vừa hoàn tất.
    """
    if not enabled:
        return None
    every_sales = min(max(int(every_sales or DEFAULT_SALES_INTERVAL), 1), 1000)
    with _LOCK:
        state = _read_state()
        count = int(state.get("sales_since_backup") or 0) + 1
        state["sales_since_backup"] = count
        state["last_sale_at"] = _now_iso()
        _write_state(state)
        if count < every_sales:
            return None
        path = create_verified_backup("auto_sales")
        state["sales_since_backup"] = 0
        state["last_backup_at"] = _now_iso()
        state["last_backup_path"] = path
        _write_state(state)
        prune_old_backups()
        return path


def periodic_backup_tick(enabled: bool = True, interval_text: str = "10m") -> str | None:
    """Được QTimer gọi định kỳ; chỉ tạo backup khi đã đến hạn."""
    if not enabled:
        return None
    with _LOCK:
        path = run_auto_backup_if_due(True, interval_text)
        if path:
            state = _read_state()
            state["sales_since_backup"] = 0
            state["last_backup_at"] = _now_iso()
            state["last_backup_path"] = path
            _write_state(state)
        return path


def backup_after_unclean_shutdown() -> str:
    """Tạo snapshot ngay lần mở kế tiếp sau mất điện/crash.

    Không hệ thống nào có thể chạy lệnh backup sau khi nguồn điện đã mất. Bản
    snapshot này ghi lại trạng thái SQLite đã tự phục hồi ngay khi ứng dụng mở
    lại, trước khi người dùng tiếp tục thao tác.
    """
    with _LOCK:
        path = create_verified_backup("after_unclean_shutdown")
        state = _read_state()
        state["last_unclean_recovery_at"] = _now_iso()
        state["last_backup_at"] = _now_iso()
        state["last_backup_path"] = path
        _write_state(state)
        prune_old_backups()
        return path
