from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="antu_pos_undo_test_"))

from core.migrations import run_migrations
from database import get_connection
from services.auth_service import create_user, delete_user, login
from services.undo_service import list_available, undo


def main() -> int:
    run_migrations(create_backup=False)
    assert login("admin", "admin123")
    create_user("undo_test", "Abc12345", "sales")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username='undo_test'").fetchone()
        assert row, "Không tạo được tài khoản test"
        user_id = int(row["id"])
    finally:
        conn.close()

    delete_user(user_id)
    conn = get_connection()
    try:
        assert conn.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is None
    finally:
        conn.close()

    actions = list_available()
    action = next((x for x in actions if x["entity_type"] == "user" and x["entity_id"] == str(user_id)), None)
    assert action, "Không tạo hàng đợi hoàn tác"
    undo(int(action["id"]))

    conn = get_connection()
    try:
        restored = conn.execute("SELECT username, role FROM users WHERE id=?", (user_id,)).fetchone()
        assert restored and restored["username"] == "undo_test"
        audit = conn.execute(
            "SELECT action FROM activity_logs WHERE entity_type='user' AND entity_id=? ORDER BY id",
            (str(user_id),),
        ).fetchall()
        names = [r[0] for r in audit]
        assert "Xóa tài khoản" in names, names
        assert "Hoàn tác thao tác" in names, names
    finally:
        conn.close()

    try:
        undo(int(action["id"]))
    except ValueError as exc:
        assert "đã được hoàn tác" in str(exc)
    else:
        raise AssertionError("Cho phép hoàn tác hai lần")

    print("UNDO AUDIT SMOKE TEST PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
