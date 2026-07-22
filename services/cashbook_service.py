from __future__ import annotations

from database import get_connection, get_vietnam_time
from services.auth_service import current_user

VALID_TYPES = {"receipt", "payment"}
VALID_METHODS = {"cash", "bank", "card", "other"}


def _now() -> str:
    return get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")


def _number(prefix: str) -> str:
    return prefix + get_vietnam_time().strftime("%Y%m%d%H%M%S%f")[:17]


def _active_session_id(conn, username: str):
    row = conn.execute(
        "SELECT id FROM cash_sessions WHERE username=? AND status='open' ORDER BY id DESC LIMIT 1",
        (username,),
    ).fetchone()
    return int(row[0]) if row else None


def create_transaction(transaction_type: str, amount, category: str, description: str = "",
                       payment_method: str = "cash", reference_type: str = "manual",
                       reference_id=None, reference_number: str = "", note: str = "",
                       conn=None) -> str:
    transaction_type = str(transaction_type or "").strip().lower()
    payment_method = str(payment_method or "cash").strip().lower()
    value = float(amount or 0)
    if transaction_type not in VALID_TYPES:
        raise ValueError("Loại giao dịch thu/chi không hợp lệ.")
    if value <= 0:
        raise ValueError("Số tiền phải lớn hơn 0.")
    if payment_method not in VALID_METHODS:
        payment_method = "other"
    category = (category or "Khác").strip() or "Khác"
    user = current_user()
    own_conn = conn is None
    db = conn or get_connection()
    try:
        prefix = "PT" if transaction_type == "receipt" else "PC"
        number = _number(prefix)
        session_id = _active_session_id(db, user.username)
        db.execute(
            """
            INSERT INTO cashbook_transactions(
                transaction_number, transaction_type, amount, category, description,
                payment_method, reference_type, reference_id, reference_number,
                cash_session_id, created_by, note, status, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                number, transaction_type, value, category, (description or "").strip(),
                payment_method, (reference_type or "manual").strip(), reference_id,
                (reference_number or "").strip(), session_id, user.username,
                (note or "").strip(), "active", _now(),
            ),
        )
        if own_conn:
            db.commit()
        return number
    except Exception:
        if own_conn:
            db.rollback()
        raise
    finally:
        if own_conn:
            db.close()


def list_transactions(search: str = "", transaction_type: str = "all", payment_method: str = "all",
                      date_from: str = "", date_to: str = "", limit: int = 1000):
    conn = get_connection()
    try:
        sql = "SELECT * FROM cashbook_transactions WHERE status='active'"
        params = []
        kw = (search or "").strip()
        if kw:
            like = f"%{kw}%"
            sql += " AND (transaction_number LIKE ? OR category LIKE ? OR description LIKE ? OR reference_number LIKE ? OR note LIKE ?)"
            params.extend([like] * 5)
        if transaction_type in VALID_TYPES:
            sql += " AND transaction_type=?"
            params.append(transaction_type)
        if payment_method in VALID_METHODS:
            sql += " AND payment_method=?"
            params.append(payment_method)
        if date_from:
            sql += " AND date(created_at)>=date(?)"
            params.append(date_from)
        if date_to:
            sql += " AND date(created_at)<=date(?)"
            params.append(date_to)
        sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
        params.append(max(1, int(limit)))
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def summary(date_from: str = "", date_to: str = ""):
    conn = get_connection()
    try:
        where = "status='active'"
        params = []
        if date_from:
            where += " AND date(created_at)>=date(?)"
            params.append(date_from)
        if date_to:
            where += " AND date(created_at)<=date(?)"
            params.append(date_to)
        row = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type='receipt' THEN amount ELSE 0 END),0) AS receipts,
                COALESCE(SUM(CASE WHEN transaction_type='payment' THEN amount ELSE 0 END),0) AS payments,
                COUNT(*) AS count
            FROM cashbook_transactions WHERE {where}
            """,
            params,
        ).fetchone()
        receipts = float(row["receipts"] or 0)
        payments = float(row["payments"] or 0)
        return {"receipts": receipts, "payments": payments, "balance": receipts - payments, "count": int(row["count"] or 0)}
    finally:
        conn.close()


def cancel_transaction(transaction_id: int, reason: str = ""):
    from services.auth_service import has_permission
    if not has_permission("cancel_cashbook"): raise PermissionError("Chỉ Admin mới được hủy phiếu thu/chi.")
    user = current_user()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM cashbook_transactions WHERE id=?", (int(transaction_id),)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy giao dịch thu/chi.")
        if row["status"] != "active":
            raise ValueError("Giao dịch này đã được hủy trước đó.")
        if row["reference_type"] not in ("manual", ""):
            raise ValueError("Giao dịch phát sinh tự động từ nghiệp vụ khác không được hủy tại Sổ quỹ.")
        conn.execute(
            "UPDATE cashbook_transactions SET status='cancelled', cancelled_at=?, cancelled_by=?, cancel_reason=? WHERE id=?",
            (_now(), user.username, (reason or "").strip(), int(transaction_id)),
        )
        conn.commit()
        from services.activity_service import log_activity
        log_activity("Hủy phiếu thu/chi", f"#{transaction_id}: {reason}", "cashbook", "cashbook_transaction", transaction_id, before={"status":"active"}, after={"status":"cancelled"})
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
