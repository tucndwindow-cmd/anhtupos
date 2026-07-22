from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Callable

from database import get_connection, get_vietnam_time

UndoHandler = Callable[[Any, dict[str, Any]], None]
_HANDLERS: dict[str, UndoHandler] = {}


def register_handler(action_type: str, handler: UndoHandler) -> None:
    _HANDLERS[str(action_type)] = handler


def create_undo_action(
    action_type: str,
    entity_type: str,
    entity_id: str | int,
    description: str,
    payload: dict[str, Any],
    *,
    expires_hours: int = 24,
    conn=None,
) -> int:
    from services.auth_service import current_user

    own = conn is None
    db = conn or get_connection()
    try:
        now = get_vietnam_time()
        expires = now + timedelta(hours=max(1, int(expires_hours)))
        cur = db.execute(
            """
            INSERT INTO undo_actions(
                action_type, entity_type, entity_id, description, payload_json,
                created_by, created_at, expires_at, undone
            ) VALUES(?,?,?,?,?,?,?,?,0)
            """,
            (
                str(action_type), str(entity_type), str(entity_id), str(description),
                json.dumps(payload, ensure_ascii=False, default=str, sort_keys=True),
                current_user().username,
                now.strftime("%Y-%m-%d %H:%M:%S"),
                expires.strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        if own:
            db.commit()
        return int(cur.lastrowid)
    except Exception:
        if own:
            db.rollback()
        raise
    finally:
        if own:
            db.close()


def list_available(limit: int = 50) -> list[dict[str, Any]]:
    now = get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(
            """
            SELECT id, action_type, entity_type, entity_id, description,
                   created_by, created_at, expires_at
            FROM undo_actions
            WHERE undone=0 AND (expires_at='' OR expires_at>=?)
            ORDER BY id DESC LIMIT ?
            """,
            (now, max(1, int(limit))),
        ).fetchall()]
    finally:
        conn.close()


def undo(action_id: int) -> dict[str, Any]:
    from services.auth_service import current_user, has_permission
    from services.activity_service import log_activity

    if not has_permission("manage_users"):
        raise PermissionError("Bạn không có quyền hoàn tác thao tác này.")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM undo_actions WHERE id=?", (int(action_id),)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy tác vụ hoàn tác.")
        item = dict(row)
        if int(item.get("undone") or 0):
            raise ValueError("Tác vụ này đã được hoàn tác.")
        expires = str(item.get("expires_at") or "")
        if expires and expires < get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S"):
            raise ValueError("Thời hạn hoàn tác đã hết.")
        handler = _HANDLERS.get(str(item["action_type"]))
        if handler is None:
            raise ValueError("Phiên bản hiện tại không hỗ trợ hoàn tác tác vụ này.")
        payload = json.loads(item["payload_json"])
        handler(conn, payload)
        user = current_user().username
        conn.execute(
            "UPDATE undo_actions SET undone=1, undone_by=?, undone_at=? WHERE id=? AND undone=0",
            (user, get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S"), int(action_id)),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    log_activity(
        "Hoàn tác thao tác", item.get("description", ""), "undo",
        item.get("entity_type", ""), item.get("entity_id", ""),
        before={"undo_action_id": action_id}, after={"restored": True},
    )
    return item


def _restore_deleted_user(conn, payload: dict[str, Any]) -> None:
    row = payload["row"]
    exists = conn.execute("SELECT 1 FROM users WHERE username=?", (row["username"],)).fetchone()
    if exists:
        raise ValueError("Tên đăng nhập đã tồn tại, không thể hoàn tác.")
    conn.execute(
        """
        INSERT INTO users(id, username, password, role, must_change_password)
        VALUES(?,?,?,?,?)
        """,
        (
            int(row["id"]), row["username"], row["password"], row["role"],
            int(row.get("must_change_password") or 0),
        ),
    )


register_handler("restore_deleted_user", _restore_deleted_user)
