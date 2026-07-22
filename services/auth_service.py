from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

from database import get_connection

ROLE_ADMIN = "admin"
ROLE_SALES = "sales"
ROLE_WAREHOUSE = "warehouse"

ROLE_LABELS = {
    ROLE_ADMIN: "Chủ cửa hàng / Admin",
    ROLE_SALES: "Nhân viên bán hàng",
    ROLE_WAREHOUSE: "Nhân viên kho",
}

ROLE_PERMISSIONS = {
    ROLE_ADMIN: {"*"},
    ROLE_SALES: {
        "dashboard", "sales", "invoices", "customers", "debts", "cashbook", "shifts",
        "create_sale", "view_invoice", "collect_customer_debt", "create_cashbook",
    },
    ROLE_WAREHOUSE: {
        "dashboard", "products", "inventory", "purchases", "purchase_history", "labels", "shifts",
        "suppliers", "view_inventory", "create_purchase",
    },
}

ADMIN_ONLY_ACTIONS = {
    "reports", "bi", "hkd_accounting", "settings", "staff", "delete_invoice", "delete_purchase", "view_profit",
    "return_invoice", "adjust_stock", "stocktake", "pay_supplier_debt", "cancel_cashbook",
    "clear_activity", "view_activity", "manage_permissions",
}

PBKDF2_PREFIX = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 260_000
DEFAULT_ADMIN_PASSWORD = "admin123"


@dataclass
class CurrentUser:
    id: int
    username: str
    role: str
    must_change_password: bool = False

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)

    def can(self, permission: str) -> bool:
        if self.role == ROLE_ADMIN:
            return True
        return permission in ROLE_PERMISSIONS.get(self.role, set())


_current_user: CurrentUser | None = None


def _legacy_sha256(password: str) -> str:
    return hashlib.sha256((password or "").encode("utf-8")).hexdigest()


def hash_password(password: str, *, salt: bytes | None = None, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Create a salted PBKDF2 password hash suitable for local account storage."""
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), salt, iterations)
    return f"{PBKDF2_PREFIX}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> tuple[bool, bool]:
    """Return (valid, needs_upgrade). Supports old plaintext/SHA256 rows."""
    encoded = str(encoded or "")
    if encoded.startswith(PBKDF2_PREFIX + "$"):
        try:
            _, iterations_text, salt_hex, digest_hex = encoded.split("$", 3)
            iterations = int(iterations_text)
            actual = hashlib.pbkdf2_hmac(
                "sha256", (password or "").encode("utf-8"), bytes.fromhex(salt_hex), iterations
            ).hex()
            return hmac.compare_digest(actual, digest_hex), iterations < PBKDF2_ITERATIONS
        except (ValueError, TypeError):
            return False, False

    # Previous releases used unsalted SHA256.
    if len(encoded) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in encoded):
        return hmac.compare_digest(_legacy_sha256(password), encoded.lower()), True

    # Very old databases may contain plaintext.
    return hmac.compare_digest(encoded, password or ""), True


def validate_new_password(password: str) -> None:
    if len(password or "") < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")
    if password.lower() in {"password", "12345678", "admin123"}:
        raise ValueError("Mật khẩu này quá dễ đoán. Hãy chọn mật khẩu khác.")


def _ensure_security_columns(conn) -> None:
    """Cột bảo mật được tạo bởi core.migrations."""
    return None

def ensure_default_admin():
    conn = get_connection()
    try:
        _ensure_security_columns(conn)
        row = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()
        if not row:
            conn.execute(
                "INSERT INTO users(username,password,role,must_change_password) VALUES(?,?,?,1)",
                ("admin", hash_password(DEFAULT_ADMIN_PASSWORD), ROLE_ADMIN),
            )
        conn.commit()
    finally:
        conn.close()


def login(username: str, password: str) -> CurrentUser | None:
    ensure_default_admin()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username=?", (username.strip(),)).fetchone()
        if not row:
            return None
        valid, needs_upgrade = verify_password(password, row["password"])
        if not valid:
            return None
        if needs_upgrade:
            conn.execute("UPDATE users SET password=? WHERE id=?", (hash_password(password), row["id"]))
            conn.commit()
        user = CurrentUser(
            int(row["id"]), row["username"], row["role"] or ROLE_SALES,
            bool(row["must_change_password"] if "must_change_password" in row.keys() else 0),
        )
        set_current_user(user)
        try:
            from services.activity_service import log_activity
            log_activity(
                "Đăng nhập",
                f"Tài khoản {user.username} đăng nhập thành công",
                category="security",
                entity_type="user",
                entity_id=user.id,
                success=True,
            )
        except Exception:
            pass
        return user
    finally:
        conn.close()


def change_password(user_id: int, current_password: str, new_password: str) -> None:
    validate_new_password(new_password)
    conn = get_connection()
    try:
        row = conn.execute("SELECT password FROM users WHERE id=?", (user_id,)).fetchone()
        if not row or not verify_password(current_password, row["password"])[0]:
            raise ValueError("Mật khẩu hiện tại không đúng.")
        conn.execute(
            "UPDATE users SET password=?, must_change_password=0 WHERE id=?",
            (hash_password(new_password), user_id),
        )
        conn.commit()
        if _current_user and _current_user.id == user_id:
            _current_user.must_change_password = False
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def set_current_user(user: CurrentUser | None):
    global _current_user
    _current_user = user


def current_user() -> CurrentUser:
    global _current_user
    if _current_user is None:
        _current_user = CurrentUser(0, "admin", ROLE_ADMIN)
    return _current_user


def has_permission(permission: str) -> bool:
    return current_user().can(permission)


def list_users(search: str = ""):
    ensure_default_admin()
    conn = get_connection()
    try:
        kw = f"%{search.strip()}%"
        return [dict(r) for r in conn.execute(
            "SELECT id, username, role FROM users WHERE username LIKE ? ORDER BY id", (kw,)
        ).fetchall()]
    finally:
        conn.close()


def create_user(username: str, password: str, role: str):
    username = username.strip()
    if not username or not password:
        raise ValueError("Bạn phải nhập tên đăng nhập và mật khẩu.")
    validate_new_password(password)
    if role not in ROLE_LABELS:
        raise ValueError("Vai trò không hợp lệ.")
    conn = get_connection()
    try:
        _ensure_security_columns(conn)
        conn.execute(
            "INSERT INTO users(username,password,role,must_change_password) VALUES(?,?,?,0)",
            (username, hash_password(password), role),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_user(user_id: int, username: str, role: str, password: str = ""):
    username = username.strip()
    if not username:
        raise ValueError("Tên đăng nhập không được để trống.")
    if role not in ROLE_LABELS:
        raise ValueError("Vai trò không hợp lệ.")
    if password:
        validate_new_password(password)
    conn = get_connection()
    try:
        _ensure_security_columns(conn)
        if password:
            conn.execute(
                "UPDATE users SET username=?, role=?, password=?, must_change_password=0 WHERE id=?",
                (username, role, hash_password(password), user_id),
            )
        else:
            conn.execute("UPDATE users SET username=?, role=? WHERE id=?", (username, role, user_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_user(user_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            return
        admin_count = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
        if row["role"] == ROLE_ADMIN and admin_count <= 1:
            raise ValueError("Không thể xóa Admin cuối cùng.")
        from services.undo_service import create_undo_action
        create_undo_action(
            "restore_deleted_user", "user", user_id,
            f"Khôi phục tài khoản {row['username']}",
            {"row": dict(row)}, conn=conn, expires_hours=24,
        )
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.commit()
        from services.activity_service import log_activity
        log_activity(
            "Xóa tài khoản", row["username"], "user", "user", user_id,
            before={"username": row["username"], "role": row["role"]}, after={"deleted": True},
        )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
