from __future__ import annotations

import hashlib
import json
import secrets
import time
from pathlib import Path
from typing import Any

from core.paths import app_data_dir

PAIR_TTL_SECONDS = 300
MAX_DEVICES_DEFAULT = 5
PAIR_STATE_PATH = app_data_dir() / "mobile_pairing.json"
AUDIT_PATH = app_data_dir() / "mobile_pairing_audit.jsonl"


def _load() -> dict[str, Any]:
    try:
        data = json.loads(PAIR_STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("devices", {})
            data.setdefault("failed_attempts", {})
            return data
    except Exception:
        pass
    return {"pair_code_hash": "", "pair_expires_at": 0, "devices": {}, "failed_attempts": {}}


def _save(data: dict[str, Any]) -> None:
    PAIR_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PAIR_STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(PAIR_STATE_PATH)


def _audit(event: str, **details: Any) -> None:
    try:
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        row = {"time": int(time.time()), "event": event, **details}
        with AUDIT_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_pair_code() -> tuple[str, int]:
    code = secrets.token_urlsafe(24)
    expires = int(time.time()) + PAIR_TTL_SECONDS
    data = _load()
    data["pair_code_hash"] = _hash(code)
    data["pair_expires_at"] = expires
    data["failed_attempts"] = {}
    _save(data)
    _audit("pair_code_created", expires_at=expires)
    return code, expires


def _active_device_count(data: dict[str, Any]) -> int:
    return sum(1 for item in data.get("devices", {}).values() if isinstance(item, dict) and not item.get("revoked"))


def consume_pair_code(
    code: str,
    device_name: str = "Android",
    *,
    device_id: str = "",
    platform: str = "Android",
    app_version: str = "",
    remote_ip: str = "",
    max_devices: int = MAX_DEVICES_DEFAULT,
) -> tuple[str | None, str]:
    data = _load()
    now = int(time.time())
    remote_key = remote_ip or "unknown"
    attempts = data.setdefault("failed_attempts", {})
    recent = [int(x) for x in attempts.get(remote_key, []) if now - int(x) < 60]
    if len(recent) >= 8:
        _audit("pair_rate_limited", remote_ip=remote_ip)
        return None, "rate_limited"

    if int(data.get("pair_expires_at", 0)) < now:
        recent.append(now); attempts[remote_key] = recent; _save(data)
        return None, "expired"
    if not secrets.compare_digest(str(data.get("pair_code_hash", "")), _hash(code.strip())):
        recent.append(now); attempts[remote_key] = recent; _save(data)
        _audit("pair_failed", remote_ip=remote_ip)
        return None, "invalid"

    devices = data.setdefault("devices", {})
    normalized_device_id = (device_id or "").strip()[:120]
    existing_key = ""
    if normalized_device_id:
        for key, item in devices.items():
            if isinstance(item, dict) and item.get("device_id") == normalized_device_id:
                existing_key = key
                break

    if not existing_key and _active_device_count(data) >= max(1, int(max_devices)):
        _audit("pair_device_limit", device_name=device_name, remote_ip=remote_ip)
        return None, "device_limit"

    token = secrets.token_urlsafe(32)
    token_hash = _hash(token)
    if existing_key:
        devices.pop(existing_key, None)
    devices[token_hash] = {
        "name": (device_name or "Android")[:80],
        "device_id": normalized_device_id,
        "platform": (platform or "Android")[:40],
        "app_version": (app_version or "")[:40],
        "paired_at": now,
        "last_seen": now,
        "last_ip": remote_ip[:64],
        "revoked": False,
    }
    data["pair_code_hash"] = ""
    data["pair_expires_at"] = 0
    data["failed_attempts"] = {}
    _save(data)
    _audit("device_paired", device_id=normalized_device_id, device_name=device_name, remote_ip=remote_ip)
    return token, "ok"


def validate_device_token(token: str, remote_ip: str = "") -> dict[str, Any] | None:
    if not token:
        return None
    data = _load()
    token_hash = _hash(token)
    item = data.get("devices", {}).get(token_hash)
    if not isinstance(item, dict) or item.get("revoked"):
        return None
    item["last_seen"] = int(time.time())
    if remote_ip:
        item["last_ip"] = remote_ip[:64]
    _save(data)
    return {"id": token_hash[:12], **item}


def list_devices() -> list[dict[str, Any]]:
    data = _load()
    result = []
    for key, value in data.get("devices", {}).items():
        if isinstance(value, dict):
            result.append({"id": key[:12], **value})
    return sorted(result, key=lambda x: int(x.get("last_seen", 0)), reverse=True)


def revoke_device(device_id_prefix: str) -> bool:
    prefix = (device_id_prefix or "").strip().lower()
    if not prefix:
        return False
    data = _load()
    for key, item in data.get("devices", {}).items():
        if key.lower().startswith(prefix) and isinstance(item, dict):
            item["revoked"] = True
            item["revoked_at"] = int(time.time())
            _save(data)
            _audit("device_revoked", device_id=key[:12], device_name=item.get("name", ""))
            return True
    return False


def restore_device(device_id_prefix: str) -> bool:
    prefix = (device_id_prefix or "").strip().lower()
    data = _load()
    for key, item in data.get("devices", {}).items():
        if key.lower().startswith(prefix) and isinstance(item, dict):
            item["revoked"] = False
            item.pop("revoked_at", None)
            _save(data)
            _audit("device_restored", device_id=key[:12], device_name=item.get("name", ""))
            return True
    return False


def remove_device(device_id_prefix: str) -> bool:
    prefix = (device_id_prefix or "").strip().lower()
    data = _load()
    for key in list(data.get("devices", {})):
        if key.lower().startswith(prefix):
            item = data["devices"].pop(key)
            _save(data)
            _audit("device_removed", device_id=key[:12], device_name=item.get("name", "") if isinstance(item, dict) else "")
            return True
    return False
