from __future__ import annotations

import hashlib
import json
import secrets
import time
from pathlib import Path
from typing import Any

from core.paths import app_data_dir

PAIR_TTL_SECONDS = 300
PAIR_STATE_PATH = app_data_dir() / "mobile_pairing.json"


def _load() -> dict[str, Any]:
    try:
        data = json.loads(PAIR_STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("devices", {})
            return data
    except Exception:
        pass
    return {"pair_code_hash": "", "pair_expires_at": 0, "devices": {}}


def _save(data: dict[str, Any]) -> None:
    PAIR_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PAIR_STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(PAIR_STATE_PATH)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_pair_code() -> tuple[str, int]:
    code = secrets.token_urlsafe(24)
    expires = int(time.time()) + PAIR_TTL_SECONDS
    data = _load()
    data["pair_code_hash"] = _hash(code)
    data["pair_expires_at"] = expires
    _save(data)
    return code, expires


def consume_pair_code(code: str, device_name: str = "Android") -> str | None:
    data = _load()
    if int(data.get("pair_expires_at", 0)) < int(time.time()):
        return None
    if not secrets.compare_digest(str(data.get("pair_code_hash", "")), _hash(code.strip())):
        return None
    token = secrets.token_urlsafe(32)
    token_hash = _hash(token)
    data["pair_code_hash"] = ""
    data["pair_expires_at"] = 0
    devices = data.setdefault("devices", {})
    devices[token_hash] = {
        "name": (device_name or "Android")[:80],
        "paired_at": int(time.time()),
        "last_seen": int(time.time()),
        "revoked": False,
    }
    _save(data)
    return token


def validate_device_token(token: str) -> bool:
    if not token:
        return False
    data = _load()
    item = data.get("devices", {}).get(_hash(token))
    if not isinstance(item, dict) or item.get("revoked"):
        return False
    item["last_seen"] = int(time.time())
    _save(data)
    return True


def list_devices() -> list[dict[str, Any]]:
    data = _load()
    result = []
    for key, value in data.get("devices", {}).items():
        if isinstance(value, dict):
            result.append({"id": key[:12], **value})
    return sorted(result, key=lambda x: int(x.get("last_seen", 0)), reverse=True)
