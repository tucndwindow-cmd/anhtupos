from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import platform
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.exceptions import InvalidSignature

from core.data_layout import normalize_legacy_data_layout
from core.paths import ensure_app_dirs, LICENSE_PATH, MACHINE_ID_PATH, LICENSE_DIR

# Legacy compatibility only. New commercial licenses MUST use ANTU1 RSA signatures.
# This value is retained solely to validate already-issued ANTU2/local state files.
LEGACY_SECRET = b"ANTU_POS_OFFLINE_LICENSE_V2_2026"
LICENSE_FORMAT = 2
STATE_PATH = LICENSE_DIR / "license_state.json"
CLOCK_TOLERANCE = timedelta(hours=6)
RSA_PREFIX = "ANTU1"
RSA_PUBLIC_KEY_PATH = Path(__file__).resolve().parent / "assets" / "license" / "public_key.pem"

ensure_app_dirs()
normalize_legacy_data_layout()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign(payload: dict[str, Any]) -> str:
    return hmac.new(LEGACY_SECRET, _canonical(payload), hashlib.sha256).hexdigest().upper()


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _windows_machine_material() -> str:
    """Return stable Windows hardware/OS identifiers without external packages."""
    if os.name != "nt":
        return ""
    values: list[str] = []
    commands = [
        ["reg", "query", r"HKLM\SOFTWARE\Microsoft\Cryptography", "/v", "MachineGuid"],
        ["wmic", "csproduct", "get", "UUID", "/value"],
        ["wmic", "baseboard", "get", "SerialNumber", "/value"],
    ]
    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=4, check=False)
            text = (result.stdout or "").strip()
            if text:
                values.append(text)
        except Exception:
            continue
    return "|".join(values)


def _derive_machine_id() -> str:
    test_id = os.environ.get("ANTU_TEST_MACHINE_ID", "").strip()
    if test_id and os.environ.get("ANTU_TEST_MODE") == "1":
        return test_id.upper()
    material = _windows_machine_material()
    if not material:
        material = "|".join([platform.system(), platform.node(), platform.machine()])
    if not material.strip("|"):
        material = str(uuid.uuid4())
    return hashlib.sha256(("ANTU-POS-HWID-V1|" + material).encode("utf-8", errors="ignore")).hexdigest()[:16].upper()


def get_machine_id() -> str:
    # Preserve an existing installation ID so legitimate customers are not
    # unexpectedly deactivated during upgrade. New installations receive a
    # stable hardware-derived identifier rather than a random UUID.
    if MACHINE_ID_PATH.exists():
        value = MACHINE_ID_PATH.read_text(encoding="utf-8").strip().upper()
        if value:
            return value
    machine_id = _derive_machine_id()
    _atomic_write(MACHINE_ID_PATH, machine_id)
    return machine_id


def _normalize_plan(plan: str | int) -> tuple[str, int | None]:
    raw = str(plan).strip().upper()
    aliases = {
        "30": ("MONTHLY", 30),
        "MONTH": ("MONTHLY", 30),
        "MONTHLY": ("MONTHLY", 30),
        "365": ("YEARLY", 365),
        "YEAR": ("YEARLY", 365),
        "YEARLY": ("YEARLY", 365),
        "FOREVER": ("LIFETIME", None),
        "LIFETIME": ("LIFETIME", None),
        "PERMANENT": ("LIFETIME", None),
    }
    if raw not in aliases:
        raise ValueError("Gói license phải là MONTHLY, YEARLY hoặc LIFETIME")
    return aliases[raw]


def generate_license(machine_id: str, days: str | int = "LIFETIME") -> str:
    """Legacy API intentionally disabled in commercial builds.

    Generate customer keys only with ANTU License Manager (ANTU1 RSA). Keeping
    a symmetric key generator in the client would allow forged licenses.
    """
    raise RuntimeError("Tạo key ANTU2 đã bị vô hiệu hóa. Hãy dùng ANTU License Manager RSA.")


def _decode_key(key: str) -> dict[str, Any] | None:
    try:
        prefix, body, signature = key.strip().split(".", 2)
        if prefix != "ANTU2":
            return None
        payload = json.loads(_b64decode(body).decode("utf-8"))
        expected = _sign(payload)[:32]
        if not hmac.compare_digest(signature.upper(), expected):
            return None
        if int(payload.get("v", 0)) != LICENSE_FORMAT:
            return None
        return payload
    except Exception:
        return None




def _decode_rsa_key(key: str) -> dict[str, Any] | None:
    """Decode and verify ANTU1 RSA-signed keys created by License Manager 3.1.0."""
    try:
        prefix, body, signature = key.strip().split(".", 2)
        if prefix != RSA_PREFIX:
            return None
        payload_bytes = _b64decode(body)
        signature_bytes = _b64decode(signature)
        payload = json.loads(payload_bytes.decode("utf-8"))
        public_key = serialization.load_pem_public_key(RSA_PUBLIC_KEY_PATH.read_bytes())
        public_key.verify(
            signature_bytes,
            _canonical(payload),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH,
            ),
            hashes.SHA256(),
        )
        if int(payload.get("version", 0)) != 1:
            return None
        if payload.get("product") != "AN TU POS Professional":
            return None
        return payload
    except (ValueError, OSError, json.JSONDecodeError, InvalidSignature):
        return None
    except Exception:
        return None


def _rsa_plan(payload: dict[str, Any]) -> tuple[str, int | None]:
    plan = str(payload.get("plan", "")).strip().lower()
    if plan == "month":
        return "MONTHLY", 30
    if plan == "year":
        return "YEARLY", 365
    if plan == "lifetime":
        return "LIFETIME", None
    raise ValueError("Gói license RSA không hợp lệ")

def _legacy_forever_key(machine_id: str) -> str:
    raw = f"{machine_id}|FOREVER|ANTU_POS_SECRET"
    return hashlib.sha256(raw.encode()).hexdigest()[:20].upper()


def verify_license(key: str, days: str | int = "LIFETIME") -> bool:
    """Validate an activation key for this machine.

    `days` is retained for compatibility with older callers. New keys carry
    their own plan. Legacy FOREVER keys remain valid to avoid locking out
    existing customers.
    """
    machine = get_machine_id()
    payload = _decode_key(key)
    if payload:
        return payload.get("machine_id", "").upper() == machine
    rsa_payload = _decode_rsa_key(key)
    if rsa_payload:
        return str(rsa_payload.get("machine_id", "")).strip().upper() == machine
    try:
        plan, _ = _normalize_plan(days)
    except ValueError:
        return False
    return plan == "LIFETIME" and hmac.compare_digest(key.strip().upper(), _legacy_forever_key(machine))


@dataclass(frozen=True)
class LicenseStatus:
    valid: bool
    reason: str
    plan: str | None = None
    activated_at: str | None = None
    expires_at: str | None = None
    days_remaining: int | None = None
    legacy: bool = False


def _state_signature(state: dict[str, Any]) -> str:
    unsigned = {k: v for k, v in state.items() if k != "signature"}
    return _sign(unsigned)


def _load_state() -> dict[str, Any] | None:
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        signature = str(state.get("signature", ""))
        if not hmac.compare_digest(signature, _state_signature(state)):
            return None
        return state
    except Exception:
        return None


def _save_state(state: dict[str, Any]) -> None:
    state = dict(state)
    state["signature"] = _state_signature(state)
    _atomic_write(STATE_PATH, json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True))


def activate_license(key: str, now: datetime | None = None) -> LicenseStatus:
    now = (now or _utc_now()).astimezone(timezone.utc)
    machine = get_machine_id()
    key = key.strip()
    payload = _decode_key(key)
    rsa_payload = _decode_rsa_key(key)

    if rsa_payload is not None:
        if str(rsa_payload.get("machine_id", "")).strip().upper() != machine:
            return LicenseStatus(False, "Key không thuộc máy này")
        try:
            plan, _duration_days = _rsa_plan(rsa_payload)
        except ValueError as exc:
            return LicenseStatus(False, str(exc))
        issued_at = str(rsa_payload.get("issued_at", "")).strip()
        expires_value = str(rsa_payload.get("expires_at", "")).strip()
        try:
            issued_dt = datetime.fromisoformat(issued_at).replace(tzinfo=timezone.utc)
            expires_dt = datetime.fromisoformat(expires_value).replace(tzinfo=timezone.utc) if expires_value else None
        except ValueError:
            return LicenseStatus(False, "Ngày hiệu lực trong key không hợp lệ")
        if now < issued_dt - CLOCK_TOLERANCE:
            return LicenseStatus(False, "Key chưa đến ngày hiệu lực")
        if expires_dt is not None and now > expires_dt + CLOCK_TOLERANCE:
            return LicenseStatus(False, "Key đã hết hạn")
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        existing = _load_state()
        if existing and existing.get("machine_id") == machine and existing.get("key_hash") == key_hash:
            return check_license(now)
        _atomic_write(LICENSE_PATH, key)
        state = {
            "v": LICENSE_FORMAT,
            "machine_id": machine,
            "key_hash": key_hash,
            "plan": plan,
            "activated_at": _iso(now),
            "expires_at": _iso(expires_dt) if expires_dt else None,
            "last_seen_at": _iso(now),
            "legacy": False,
            "format": "ANTU1-RSA",
            "serial": rsa_payload.get("serial", ""),
            "customer": rsa_payload.get("customer", ""),
        }
        _save_state(state)
        remaining = None if expires_dt is None else max(0, (expires_dt.date() - now.date()).days)
        return LicenseStatus(True, "Kích hoạt thành công", plan, state["activated_at"], state["expires_at"], remaining, False)

    if payload is None:
        if hmac.compare_digest(key.upper(), _legacy_forever_key(machine)):
            _atomic_write(LICENSE_PATH, key.upper())
            state = {
                "v": LICENSE_FORMAT,
                "machine_id": machine,
                "key_hash": hashlib.sha256(key.upper().encode()).hexdigest(),
                "plan": "LIFETIME",
                "activated_at": _iso(now),
                "expires_at": None,
                "last_seen_at": _iso(now),
                "legacy": True,
            }
            _save_state(state)
            return LicenseStatus(True, "Kích hoạt thành công", "LIFETIME", state["activated_at"], None, None, True)
        return LicenseStatus(False, "Key không hợp lệ")

    if payload.get("machine_id", "").upper() != machine:
        return LicenseStatus(False, "Key không thuộc máy này")

    # A timed key starts only once. Re-entering the same key must not reset
    # its activation/expiry dates. A newly generated key has a different nonce
    # and may be used to renew the license.
    existing = _load_state()
    key_hash = hashlib.sha256(key.encode()).hexdigest()
    if existing and existing.get("machine_id") == machine and existing.get("key_hash") == key_hash:
        return check_license(now)

    plan = str(payload.get("plan", ""))
    duration_days = payload.get("duration_days")
    expires_at = None if plan == "LIFETIME" else now + timedelta(days=int(duration_days))
    _atomic_write(LICENSE_PATH, key)
    state = {
        "v": LICENSE_FORMAT,
        "machine_id": machine,
        "key_hash": hashlib.sha256(key.encode()).hexdigest(),
        "plan": plan,
        "activated_at": _iso(now),
        "expires_at": _iso(expires_at) if expires_at else None,
        "last_seen_at": _iso(now),
        "legacy": False,
    }
    _save_state(state)
    return LicenseStatus(True, "Kích hoạt thành công", plan, state["activated_at"], state["expires_at"], duration_days)


def check_license(now: datetime | None = None) -> LicenseStatus:
    now = (now or _utc_now()).astimezone(timezone.utc)
    try:
        key = LICENSE_PATH.read_text(encoding="utf-8").strip()
    except Exception:
        return LicenseStatus(False, "Chưa kích hoạt")

    machine = get_machine_id()
    payload = _decode_key(key)
    rsa_payload = _decode_rsa_key(key)
    legacy = payload is None and rsa_payload is None and hmac.compare_digest(key.upper(), _legacy_forever_key(machine))
    if not payload and not rsa_payload and not legacy:
        return LicenseStatus(False, "File license không hợp lệ")
    if payload and payload.get("machine_id", "").upper() != machine:
        return LicenseStatus(False, "License không thuộc máy này")
    if rsa_payload and str(rsa_payload.get("machine_id", "")).strip().upper() != machine:
        return LicenseStatus(False, "License không thuộc máy này")

    state = _load_state()
    if not state:
        # Preserve older lifetime customers by rebuilding their local state.
        if legacy:
            return activate_license(key, now)
        return LicenseStatus(False, "Trạng thái license bị thiếu hoặc đã bị thay đổi")

    if state.get("machine_id") != machine:
        return LicenseStatus(False, "Trạng thái license không thuộc máy này")
    if state.get("key_hash") != hashlib.sha256(key.encode()).hexdigest():
        return LicenseStatus(False, "Key và trạng thái license không khớp")

    try:
        last_seen = _parse_iso(state["last_seen_at"])
    except Exception:
        return LicenseStatus(False, "Mốc thời gian license không hợp lệ")
    if now + CLOCK_TOLERANCE < last_seen:
        return LicenseStatus(False, "Ngày giờ hệ thống đã bị chỉnh lùi bất thường")

    plan = state.get("plan")
    expires_text = state.get("expires_at")
    if expires_text:
        try:
            expires = _parse_iso(expires_text)
        except Exception:
            return LicenseStatus(False, "Ngày hết hạn license không hợp lệ")
        if now > expires:
            return LicenseStatus(False, "License đã hết hạn", plan, state.get("activated_at"), expires_text, 0, bool(state.get("legacy")))
        remaining = max(0, (expires.date() - now.date()).days)
    else:
        remaining = None

    state["last_seen_at"] = _iso(max(now, last_seen))
    _save_state(state)
    return LicenseStatus(True, "License hợp lệ", plan, state.get("activated_at"), expires_text, remaining, bool(state.get("legacy")))
