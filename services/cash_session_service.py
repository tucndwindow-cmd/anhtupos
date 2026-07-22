from __future__ import annotations

from database import get_connection, get_vietnam_time
from services.auth_service import current_user


def _now():
    return get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")


def _session_no():
    return "CA" + get_vietnam_time().strftime("%Y%m%d%H%M%S")


def active_session(username: str | None = None):
    user = current_user()
    username = username or user.username
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM cash_sessions WHERE username=? AND status='open' ORDER BY id DESC LIMIT 1",
            (username,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def open_session(opening_cash=0, note=""):
    user = current_user()
    if active_session(user.username):
        raise ValueError("Tài khoản này đang có ca mở. Hãy đóng ca trước khi mở ca mới.")
    opening_cash = float(opening_cash or 0)
    if opening_cash < 0:
        raise ValueError("Tiền đầu ca không được âm.")
    conn = get_connection()
    try:
        no = _session_no()
        conn.execute(
            """
            INSERT INTO cash_sessions(session_number,user_id,username,opening_cash,note_open,status,opened_at)
            VALUES(?,?,?,?,?,?,?)
            """,
            (no, user.id, user.username, opening_cash, note.strip(), "open", _now())
        )
        conn.commit()
        return no
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def session_sales_summary(session_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT payment_method, COUNT(*) AS cnt,
                   COALESCE(SUM(total_amount),0) AS total,
                   COALESCE(SUM(paid_amount),0) AS paid
            FROM sales
            WHERE cash_session_id=?
              AND COALESCE(status,'') NOT IN ('cancelled','deleted')
            GROUP BY payment_method
            """,
            (session_id,),
        ).fetchall()
        summary = {
            "cash_sales": 0.0,
            "transfer_sales": 0.0,
            "card_sales": 0.0,
            "other_sales": 0.0,
            "total_sales": 0.0,
            "invoice_count": 0,
        }
        for r in rows:
            method = r["payment_method"] or "cash"
            total = float(r["total"] or 0)
            cnt = int(r["cnt"] or 0)
            summary["invoice_count"] += cnt
            summary["total_sales"] += total
            if method == "cash":
                summary["cash_sales"] += total
            elif method == "debt":
                # Hóa đơn ghi nợ có thể thu trước một phần. Vì dữ liệu hiện tại
                # chưa lưu riêng phương thức của khoản trả trước, POS mặc định
                # khoản này là tiền mặt để chốt ca không bị thiếu.
                summary["cash_sales"] += min(total, float(r["paid"] or 0))
            elif method in ("transfer", "bank"):
                summary["transfer_sales"] += total
            elif method == "card":
                summary["card_sales"] += total
            else:
                summary["other_sales"] += total
        # Module 74: thu/chi tiền mặt trong ca phải đi vào tiền dự kiến cuối ca.
        try:
            cashbook = conn.execute(
                """SELECT
                       COALESCE(SUM(CASE WHEN transaction_type='receipt' AND payment_method='cash' AND status='active' THEN amount ELSE 0 END),0) receipts,
                       COALESCE(SUM(CASE WHEN transaction_type='payment' AND payment_method='cash' AND status='active' THEN amount ELSE 0 END),0) payments
                   FROM cashbook_transactions WHERE cash_session_id=?""",
                (session_id,),
            ).fetchone()
            summary["cash_receipts"] = float(cashbook["receipts"] or 0)
            summary["cash_payments"] = float(cashbook["payments"] or 0)
        except Exception:
            summary["cash_receipts"] = 0.0
            summary["cash_payments"] = 0.0
        return summary
    finally:
        conn.close()


def close_session(session_id: int, closing_cash=0, note=""):
    closing_cash = float(closing_cash or 0)
    if closing_cash < 0:
        raise ValueError("Tiền cuối ca không được âm.")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM cash_sessions WHERE id=? AND status='open'", (session_id,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy ca đang mở.")
        summary = session_sales_summary(session_id)
        expected_cash = float(row["opening_cash"] or 0) + summary["cash_sales"] + summary.get("cash_receipts", 0) - summary.get("cash_payments", 0)
        difference = closing_cash - expected_cash
        conn.execute(
            """
            UPDATE cash_sessions
            SET closing_cash=?, expected_cash=?, cash_sales=?, transfer_sales=?,
                card_sales=?, total_sales=?, invoice_count=?, difference=?,
                note_close=?, status='closed', closed_at=?
            WHERE id=?
            """,
            (
                closing_cash, expected_cash, summary["cash_sales"], summary["transfer_sales"],
                summary["card_sales"] + summary.get("other_sales", 0), summary["total_sales"],
                summary["invoice_count"], difference, note.strip(), _now(), session_id,
            )
        )
        conn.commit()
        return get_session(session_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_session(session_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM cash_sessions WHERE id=?", (session_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_sessions(limit=300):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM cash_sessions ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()]
    finally:
        conn.close()


def current_session_id_for_sale():
    session = active_session()
    return session["id"] if session else None


def attach_sale_to_active_session(invoice_number: str):
    user = current_user()
    session = active_session(user.username)
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE sales SET cashier_username=?, cash_session_id=? WHERE invoice_number=?",
            (user.username, session["id"] if session else None, invoice_number),
        )
        conn.commit()
    finally:
        conn.close()


def shift_report_summary(session):
    if not session:
        return {}
    if session.get("status") == "open":
        summary = session_sales_summary(session["id"])
        expected_cash = float(session.get("opening_cash") or 0) + summary["cash_sales"] + summary.get("cash_receipts", 0) - summary.get("cash_payments", 0)
        return {**summary, "expected_cash": expected_cash}
    return {
        "cash_sales": float(session.get("cash_sales") or 0),
        "transfer_sales": float(session.get("transfer_sales") or 0),
        "card_sales": float(session.get("card_sales") or 0),
        "total_sales": float(session.get("total_sales") or 0),
        "invoice_count": int(session.get("invoice_count") or 0),
        "expected_cash": float(session.get("expected_cash") or 0),
        "difference": float(session.get("difference") or 0),
    }
