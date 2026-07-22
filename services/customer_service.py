from __future__ import annotations

from core.search_utils import normalize_search_text

from datetime import datetime, timedelta
from pathlib import Path

from database import get_connection, get_vietnam_time


DEFAULT_TIERS = [
    ("Đồng", 0),
    ("Bạc", 5_000_000),
    ("Vàng", 20_000_000),
    ("Bạch kim", 50_000_000),
    ("Kim cương", 100_000_000),
]

POINTS_PER_AMOUNT = 100_000.0


def _columns(conn, table):
    return {
        str(row["name"])
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }


def _ensure_schema(conn=None):
    """Schema được quản lý tập trung bởi core.migrations."""
    return None

def tier_for_spend(total_spent):
    value = float(total_spent or 0)
    tier = DEFAULT_TIERS[0][0]
    for name, threshold in DEFAULT_TIERS:
        if value >= threshold:
            tier = name
    return tier


def _sync_customer(customer_id, conn=None):
    own = conn is None
    conn = conn or get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS invoice_count,
                COALESCE(SUM(total_amount - COALESCE(returned_amount,0)),0) AS spent,
                COALESCE(SUM(profit),0) AS profit,
                MAX(created_at) AS last_purchase
            FROM sales
            WHERE customer_id=?
              AND lower(COALESCE(status,'completed')) NOT IN
                  ('cancelled','deleted','draft','held','pending')
            """,
            (int(customer_id),),
        ).fetchone()
        spent = float(row["spent"] or 0)
        conn.execute(
            """
            UPDATE customers
            SET total_spent=?, invoice_count=?, total_profit=?,
                last_purchase=?, member_tier=?
            WHERE id=?
            """,
            (
                spent,
                int(row["invoice_count"] or 0),
                float(row["profit"] or 0),
                row["last_purchase"] or "",
                tier_for_spend(spent),
                int(customer_id),
            ),
        )
        if own:
            conn.commit()
    finally:
        if own:
            conn.close()


def sync_all_customers():
    _ensure_schema()
    conn = get_connection()
    try:
        ids = [int(row["id"]) for row in conn.execute("SELECT id FROM customers")]
        for customer_id in ids:
            _sync_customer(customer_id, conn)
        conn.commit()
    finally:
        conn.close()


def list_customers(search="", tier="", inactive_days=0):
    _ensure_schema()
    sync_all_customers()
    conn = get_connection()
    try:
        where = ["1=1"]
        params = []
        if search:
            like = f"%{normalize_search_text(search)}%"
            where.append(
                "(normalize_vi(COALESCE(name,'')) LIKE ? OR normalize_vi(COALESCE(phone,'')) LIKE ? OR normalize_vi(COALESCE(customer_code,'')) LIKE ? OR normalize_vi(COALESCE(email,'')) LIKE ?)"
            )
            params.extend([like, like, like, like])
        if tier:
            where.append("member_tier=?")
            params.append(tier)
        if int(inactive_days or 0) > 0:
            cutoff = (datetime.now() - timedelta(days=int(inactive_days))).strftime("%Y-%m-%d")
            where.append(
                "(COALESCE(last_purchase,'')='' OR date(last_purchase)<date(?))"
            )
            params.append(cutoff)
        sql = (
            "SELECT * FROM customers WHERE "
            + " AND ".join(where)
            + " ORDER BY total_spent DESC, name"
        )
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def get_customer(customer_id):
    _ensure_schema()
    _sync_customer(customer_id)
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM customers WHERE id=?",
            (int(customer_id),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_customer(name, phone="", **extra):
    _ensure_schema()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO customers(
                name, phone, email, birthday, address, note,
                points, total_spent, member_tier, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(name or "").strip(),
                str(phone or "").strip(),
                str(extra.get("email") or "").strip(),
                str(extra.get("birthday") or "").strip(),
                str(extra.get("address") or "").strip(),
                str(extra.get("note") or "").strip(),
                float(extra.get("points") or 0),
                float(extra.get("total_spent") or 0),
                tier_for_spend(extra.get("total_spent") or 0),
                get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        customer_id = int(cur.lastrowid)
        conn.execute(
            "UPDATE customers SET customer_code=? WHERE id=?",
            (f"KH{customer_id:06d}", customer_id),
        )
        conn.commit()
        return customer_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_customer(customer_id, name, phone="", points=0, total_spent=0, **extra):
    _ensure_schema()
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE customers SET
                name=?, phone=?, email=?, birthday=?, address=?, note=?,
                points=?, total_spent=?, member_tier=?
            WHERE id=?
            """,
            (
                str(name or "").strip(),
                str(phone or "").strip(),
                str(extra.get("email") or "").strip(),
                str(extra.get("birthday") or "").strip(),
                str(extra.get("address") or "").strip(),
                str(extra.get("note") or "").strip(),
                float(points or 0),
                float(total_spent or 0),
                tier_for_spend(total_spent),
                int(customer_id),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_customer(customer_id):
    _ensure_schema()
    conn = get_connection()
    try:
        linked = int(
            conn.execute(
                "SELECT COUNT(*) FROM sales WHERE customer_id=?",
                (int(customer_id),),
            ).fetchone()[0]
            or 0
        )
        if linked:
            raise ValueError(
                "Khách hàng đã có lịch sử hóa đơn nên không thể xóa. "
                "Bạn có thể sửa thông tin hoặc giữ lại để đối chiếu."
            )
        conn.execute(
            "DELETE FROM customer_point_transactions WHERE customer_id=?",
            (int(customer_id),),
        )
        conn.execute("DELETE FROM customers WHERE id=?", (int(customer_id),))
        conn.commit()
    finally:
        conn.close()


def customer_stats():
    _ensure_schema()
    sync_all_customers()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(points),0) AS points,
                   COALESCE(SUM(total_spent),0) AS spent,
                   COALESCE(SUM(total_profit),0) AS profit,
                   COALESCE(SUM(CASE WHEN member_tier IN
                       ('Vàng','Bạch kim','Kim cương') THEN 1 ELSE 0 END),0) AS vip
            FROM customers
            """
        ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "points": float(row["points"] or 0),
            "spent": float(row["spent"] or 0),
            "profit": float(row["profit"] or 0),
            "vip": int(row["vip"] or 0),
        }
    finally:
        conn.close()


def add_points_transaction(
    customer_id,
    points,
    transaction_type="adjust",
    amount_reference=0,
    reference_type="",
    reference_id="",
    note="",
    created_by="",
):
    _ensure_schema()
    points = float(points or 0)
    conn = get_connection()
    try:
        existing = None
        if reference_type and reference_id:
            existing = conn.execute(
                """
                SELECT id FROM customer_point_transactions
                WHERE customer_id=? AND reference_type=? AND reference_id=?
                  AND transaction_type=?
                """,
                (
                    int(customer_id),
                    str(reference_type),
                    str(reference_id),
                    str(transaction_type),
                ),
            ).fetchone()
        if existing:
            return 0
        conn.execute(
            """
            INSERT INTO customer_point_transactions(
                customer_id, transaction_type, points, amount_reference,
                reference_type, reference_id, note, created_by, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (
                int(customer_id),
                str(transaction_type),
                points,
                float(amount_reference or 0),
                str(reference_type),
                str(reference_id),
                str(note),
                str(created_by),
                get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.execute(
            "UPDATE customers SET points=MAX(COALESCE(points,0)+?,0) WHERE id=?",
            (points, int(customer_id)),
        )
        conn.commit()
        return points
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def earn_points_for_sale(customer_id, amount, invoice_number, created_by=""):
    points = int(float(amount or 0) // POINTS_PER_AMOUNT)
    if points <= 0:
        return 0
    return add_points_transaction(
        customer_id,
        points,
        "earn",
        amount,
        "sale",
        invoice_number,
        f"Tích điểm từ hóa đơn {invoice_number}",
        created_by,
    )


def reverse_points_for_return(customer_id, refund_amount, return_number, created_by=""):
    points = int(float(refund_amount or 0) // POINTS_PER_AMOUNT)
    if points <= 0:
        return 0
    return add_points_transaction(
        customer_id,
        -points,
        "return",
        refund_amount,
        "sales_return",
        return_number,
        f"Hoàn điểm do trả hàng {return_number}",
        created_by,
    )


def reset_customer_points(customer_id):
    customer = get_customer(customer_id) or {}
    current = float(customer.get("points") or 0)
    if current <= 0:
        return
    add_points_transaction(
        customer_id,
        -current,
        "reset",
        0,
        "manual",
        f"reset-{datetime.now().timestamp()}",
        "Reset điểm thủ công",
    )


def customer_purchase_history(customer_id, limit=500):
    _ensure_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT id, invoice_number, created_at, total_amount,
                       COALESCE(returned_amount,0) AS returned_amount,
                       profit, payment_method, status
                FROM sales
                WHERE customer_id=?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(customer_id), int(limit)),
            ).fetchall()
        ]
    finally:
        conn.close()


def customer_point_history(customer_id, limit=500):
    _ensure_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT * FROM customer_point_transactions
                WHERE customer_id=?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(customer_id), int(limit)),
            ).fetchall()
        ]
    finally:
        conn.close()


def customer_debt_amount(customer_id):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(remaining_amount),0)
            FROM customer_debts
            WHERE customer_id=? AND COALESCE(remaining_amount,0)>0
            """,
            (int(customer_id),),
        ).fetchone()
        return float(row[0] or 0)
    except Exception:
        return 0.0
    finally:
        conn.close()


def export_customers_excel(customers, output_path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Khach hang"
    headers = [
        "STT", "Mã KH", "Tên khách hàng", "Số điện thoại", "Email",
        "Ngày sinh", "Địa chỉ", "Hạng", "Điểm", "Số hóa đơn",
        "Tổng đã mua", "Tổng lợi nhuận", "Lần mua cuối", "Ghi chú",
    ]
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws.cell(1, 1, "DANH SÁCH KHÁCH HÀNG & THÀNH VIÊN")
    ws.cell(1, 1).font = Font(size=16, bold=True, color="FFFFFF")
    ws.cell(1, 1).fill = PatternFill("solid", fgColor="17365D")
    ws.cell(1, 1).alignment = Alignment(horizontal="center")

    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for col, header in enumerate(headers, 1):
        cell = ws.cell(3, col, header)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DBEAFE")
        cell.border = border
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    for index, customer in enumerate(customers, 1):
        values = [
            index,
            customer.get("customer_code", ""),
            customer.get("name", ""),
            customer.get("phone", ""),
            customer.get("email", ""),
            customer.get("birthday", ""),
            customer.get("address", ""),
            customer.get("member_tier", ""),
            customer.get("points", 0),
            customer.get("invoice_count", 0),
            customer.get("total_spent", 0),
            customer.get("total_profit", 0),
            customer.get("last_purchase", ""),
            customer.get("note", ""),
        ]
        row = index + 3
        for col, value in enumerate(values, 1):
            cell = ws.cell(row, col, value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        for col in (11, 12):
            ws.cell(row, col).number_format = '#,##0 "đ"'

    widths = [7, 14, 25, 16, 25, 13, 32, 14, 10, 12, 18, 18, 20, 35]
    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:N{max(3, ws.max_row)}"
    ws.sheet_view.showGridLines = False
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
