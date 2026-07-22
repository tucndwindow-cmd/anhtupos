from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from database import DB_PATH, get_connection, get_settings, save_settings, init_db, init_settings
from core.paths import BACKUP_DIR
from core.backup_manager import create_verified_backup, restore_verified_backup, list_verified_backups, validate_sqlite_database, prune_old_backups


BACKUP_DIR = Path(BACKUP_DIR)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict:
    init_settings()
    return get_settings()


def update_settings(data: dict) -> None:
    save_settings(data)


def create_backup(target_path: str | None = None) -> str:
    path = create_verified_backup("manual", target_path)
    prune_old_backups()
    return path


def restore_backup(source_path: str) -> None:
    restore_verified_backup(source_path)
    init_db()
    init_settings()


def validate_backup_file(source_path: str) -> tuple[bool, str]:
    return validate_sqlite_database(source_path)


def list_backups() -> list[dict]:
    return list_verified_backups()


def factory_reset(include_settings: bool = False) -> None:
    conn = get_connection()
    c = conn.cursor()
    tables = [
        "sale_items",
        "sales",
        "purchase_items",
        "purchase_orders",
        "products",
        "customers",
        "suppliers",
        "users",
    ]
    for table in tables:
        try:
            c.execute(f"DELETE FROM {table}")
        except Exception:
            pass
    if include_settings:
        try:
            c.execute("DELETE FROM settings")
        except Exception:
            pass
    conn.commit()
    conn.close()
    init_db()
    init_settings()


def is_first_run_completed() -> bool:
    settings = load_settings()
    return bool(int(settings.get("first_run_completed", 1) or 0))


def complete_first_run_setup(data: dict, admin_username: str, admin_password: str) -> None:
    """Lưu thiết lập lần đầu và tài khoản admin trong một transaction."""
    from services.auth_service import hash_password, validate_new_password, ROLE_ADMIN

    admin_username = (admin_username or "").strip()
    if not admin_username:
        raise ValueError("Tên đăng nhập quản trị không được để trống.")
    validate_new_password(admin_password)
    store_name = (data.get("store_name") or "").strip()
    if not store_name:
        raise ValueError("Tên cửa hàng không được để trống.")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT id FROM users WHERE username=?", (admin_username,)).fetchone()
        encoded = hash_password(admin_password)
        if row:
            conn.execute(
                "UPDATE users SET password=?, role=?, must_change_password=0 WHERE id=?",
                (encoded, ROLE_ADMIN, row["id"]),
            )
        else:
            # Nếu database mẫu có admin mặc định, đổi tên tài khoản đó thay vì tạo admin thừa.
            default_admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()
            if default_admin:
                conn.execute(
                    "UPDATE users SET username=?, password=?, role=?, must_change_password=0 WHERE id=?",
                    (admin_username, encoded, ROLE_ADMIN, default_admin["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO users(username,password,role,must_change_password) VALUES(?,?,?,0)",
                    (admin_username, encoded, ROLE_ADMIN),
                )

        current = dict(conn.execute("SELECT * FROM settings WHERE id=1").fetchone() or {})
        merged = {**current, **data}
        conn.execute(
            """
            UPDATE settings SET store_name=?, address=?, phone=?, receipt_footer=?,
                auto_backup=?, backup_time=?, receipt_paper_size=?, receipt_printer_name=?,
                first_run_completed=1
            WHERE id=1
            """,
            (
                merged.get("store_name", "AN TU POS"), merged.get("address", ""),
                merged.get("phone", ""), merged.get("receipt_footer", "Cảm ơn quý khách!"),
                merged.get("auto_backup", "True"), merged.get("backup_time", "10m"),
                merged.get("receipt_paper_size", "80mm"), merged.get("receipt_printer_name", ""),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
