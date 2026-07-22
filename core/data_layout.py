from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Callable

from core.paths import (
    APP_DATA_DIR,
    BACKUP_DIR,
    DB_PATH,
    LICENSE_DIR,
    LICENSE_PATH,
    MACHINE_ID_PATH,
    OLD_DB_PATH,
    ensure_app_dirs,
)

LEGACY_LICENSE_PATH = APP_DATA_DIR / "license.key"
LEGACY_MACHINE_ID_PATH = APP_DATA_DIR / "machine.id"
MIGRATION_STATE_PATH = APP_DATA_DIR / "data_layout_v2.json"
LEGACY_ARCHIVE_DIR = APP_DATA_DIR / "legacy_archive"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _valid_sqlite(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size <= 0:
        return False
    try:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            row = conn.execute("PRAGMA quick_check").fetchone()
            return bool(row and str(row[0]).lower() == "ok")
        finally:
            conn.close()
    except Exception:
        return False


def _valid_text(path: Path) -> bool:
    try:
        return path.is_file() and bool(path.read_text(encoding="utf-8").strip())
    except Exception:
        return False


def _atomic_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".migrating")
    shutil.copy2(source, temporary)
    os.replace(temporary, target)


def _archive_legacy(path: Path, category: str, actions: list[dict]) -> None:
    if not path.exists():
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination_dir = LEGACY_ARCHIVE_DIR / category
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"{path.stem}_{stamp}{path.suffix}"
    shutil.move(str(path), str(destination))
    actions.append({"action": "archive", "source": str(path), "target": str(destination)})


def _normalize_one(
    canonical: Path,
    legacy: Path,
    validator: Callable[[Path], bool],
    category: str,
    actions: list[dict],
) -> None:
    canonical_valid = validator(canonical)
    legacy_valid = validator(legacy)

    if not canonical_valid and legacy_valid:
        _atomic_copy(legacy, canonical)
        if not validator(canonical):
            canonical.unlink(missing_ok=True)
            raise RuntimeError(f"Không thể xác nhận dữ liệu sau khi chuyển: {canonical}")
        actions.append({"action": "migrate", "source": str(legacy), "target": str(canonical)})
        canonical_valid = True

    if canonical.exists() and not canonical_valid:
        raise RuntimeError(f"File dữ liệu chính không hợp lệ, không tự động ghi đè: {canonical}")

    if legacy.exists() and canonical_valid:
        # Chỉ dọn file cũ sau khi file chuẩn đã được xác nhận hợp lệ.
        _archive_legacy(legacy, category, actions)


def normalize_legacy_data_layout() -> dict:
    """Chuẩn hóa dữ liệu về một đường dẫn chính, có thể chạy lặp lại an toàn.

    Đường dẫn chính:
      data/antu_pos.db
      license/license.key
      license/machine.id

    File nằm sai ở thư mục gốc AppData được chuyển vào legacy_archive sau khi
    bản chính đã được xác nhận hợp lệ. Không đụng tới database mẫu trong bộ cài.
    """
    ensure_app_dirs()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    LICENSE_DIR.mkdir(parents=True, exist_ok=True)
    LEGACY_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    actions: list[dict] = []
    _normalize_one(DB_PATH, OLD_DB_PATH, _valid_sqlite, "database", actions)
    _normalize_one(LICENSE_PATH, LEGACY_LICENSE_PATH, _valid_text, "license", actions)
    _normalize_one(MACHINE_ID_PATH, LEGACY_MACHINE_ID_PATH, _valid_text, "machine", actions)

    state = {
        "layout_version": 2,
        "completed_at": datetime.now().isoformat(timespec="seconds"),
        "canonical": {
            "database": str(DB_PATH),
            "license": str(LICENSE_PATH),
            "machine_id": str(MACHINE_ID_PATH),
        },
        "actions": actions,
    }
    temp = MIGRATION_STATE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, MIGRATION_STATE_PATH)
    return state
