from __future__ import annotations

import json
import os
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.paths import DATA_DIR, ensure_app_dirs

SESSION_STATE_FILE = DATA_DIR / "session_state.json"
SALES_DRAFT_FILE = DATA_DIR / "sales_draft.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    ensure_app_dirs()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except Exception:
        return None


def mark_app_started() -> bool:
    """Mark current run as active and return True when previous run was unclean."""
    previous = read_json(SESSION_STATE_FILE) or {}
    previous_unclean = previous.get("status") == "running"
    _atomic_write_json(
        SESSION_STATE_FILE,
        {
            "status": "running",
            "started_at": _now_iso(),
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "previous_unclean": bool(previous_unclean),
        },
    )
    return bool(previous_unclean)


def mark_app_closed_cleanly() -> None:
    state = read_json(SESSION_STATE_FILE) or {}
    state.update({"status": "closed", "closed_at": _now_iso(), "pid": os.getpid()})
    _atomic_write_json(SESSION_STATE_FILE, state)


def previous_run_was_unclean() -> bool:
    state = read_json(SESSION_STATE_FILE) or {}
    return bool(state.get("previous_unclean"))


def save_sales_draft(cart: list[dict[str, Any]], customer: dict[str, Any] | None) -> None:
    serial_cart: list[dict[str, Any]] = []
    for item in cart:
        clean = {k: v for k, v in item.items() if k not in ("product_data", "units")}
        clean["product_id"] = int(clean.get("product_id") or 0)
        serial_cart.append(clean)
    _atomic_write_json(
        SALES_DRAFT_FILE,
        {
            "schema": 1,
            "saved_at": _now_iso(),
            "cart": serial_cart,
            "customer": customer,
        },
    )


def load_sales_draft() -> dict[str, Any] | None:
    payload = read_json(SALES_DRAFT_FILE)
    if not payload or not isinstance(payload.get("cart"), list) or not payload.get("cart"):
        return None
    return payload


def clear_sales_draft() -> None:
    try:
        SALES_DRAFT_FILE.unlink(missing_ok=True)
    except Exception:
        pass
