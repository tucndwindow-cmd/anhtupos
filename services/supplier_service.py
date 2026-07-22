from __future__ import annotations

from core.search_utils import normalize_search_text

from datetime import datetime, timedelta
from pathlib import Path

from database import get_connection, get_vietnam_time


def _columns(conn, table):
    return {
        str(row["name"])
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }


def _ensure_schema(conn=None):
    """Schema được quản lý tập trung bởi core.migrations."""
    return None

def _sync_supplier(supplier_id, conn=None):
    own = conn is None
    conn = conn or get_connection()
    try:
        row = conn.execute(
            """
            SELECT COUNT(*) AS purchase_count,
                   COALESCE(SUM(total_amount),0) AS total_purchase,
                   MAX(created_at) AS last_purchase
            FROM purchase_orders
            WHERE supplier_id=?
            """,
            (int(supplier_id),),
        ).fetchone()
        conn.execute(
            """
            UPDATE suppliers SET
                purchase_count=?, total_purchase=?, last_purchase=?
            WHERE id=?
            """,
            (
                int(row["purchase_count"] or 0),
                float(row["total_purchase"] or 0),
                row["last_purchase"] or "",
                int(supplier_id),
            ),
        )
        if own:
            conn.commit()
    finally:
        if own:
            conn.close()


def sync_all_suppliers():
    _ensure_schema()
    conn = get_connection()
    try:
        ids = [int(row["id"]) for row in conn.execute("SELECT id FROM suppliers")]
        for supplier_id in ids:
            _sync_supplier(supplier_id, conn)
        conn.commit()
    finally:
        conn.close()


def supplier_debt_summary(supplier_id):
    _ensure_schema()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT COUNT(*) AS count,
                   COALESCE(SUM(total_amount),0) AS total,
                   COALESCE(SUM(paid_amount),0) AS paid,
                   COALESCE(SUM(remaining_amount),0) AS remaining,
                   COALESCE(SUM(
                       CASE WHEN remaining_amount>0
                             AND COALESCE(due_date,'')<>''
                             AND date(due_date)<date('now')
                            THEN remaining_amount ELSE 0 END
                   ),0) AS overdue
            FROM supplier_debts
            WHERE supplier_id=?
            """,
            (int(supplier_id),),
        ).fetchone()
        return {
            "count": int(row["count"] or 0),
            "total": float(row["total"] or 0),
            "paid": float(row["paid"] or 0),
            "remaining": float(row["remaining"] or 0),
            "overdue": float(row["overdue"] or 0),
        }
    finally:
        conn.close()


def _assign_missing_due_dates(conn):
    rows = conn.execute(
        """
        SELECT d.id, d.created_at, s.payment_terms_days
        FROM supplier_debts d
        LEFT JOIN suppliers s ON s.id=d.supplier_id
        WHERE COALESCE(d.due_date,'')=''
        """
    ).fetchall()
    for row in rows:
        created = str(row["created_at"] or "")[:10]
        if not created:
            continue
        try:
            due = (
                datetime.strptime(created, "%Y-%m-%d")
                + timedelta(days=int(row["payment_terms_days"] or 30))
            ).strftime("%Y-%m-%d")
            conn.execute(
                "UPDATE supplier_debts SET due_date=? WHERE id=?",
                (due, int(row["id"])),
            )
        except Exception:
            continue


def list_suppliers(search="", debt_filter="", rating=0, inactive_days=0):
    _ensure_schema()
    sync_all_suppliers()
    conn = get_connection()
    try:
        _assign_missing_due_dates(conn)
        conn.commit()
        where = ["1=1"]
        params = []
        if search:
            like = f"%{normalize_search_text(search)}%"
            where.append(
                "(normalize_vi(COALESCE(s.name,'')) LIKE ? OR normalize_vi(COALESCE(s.phone,'')) LIKE ? OR normalize_vi(COALESCE(s.address,'')) LIKE ? "
                "OR normalize_vi(COALESCE(s.supplier_code,'')) LIKE ? OR normalize_vi(COALESCE(s.email,'')) LIKE ? OR normalize_vi(COALESCE(s.tax_code,'')) LIKE ?)"
            )
            params.extend([like, like, like, like, like, like])
        if int(rating or 0) > 0:
            where.append("COALESCE(s.rating,3)>=?")
            params.append(int(rating))
        if int(inactive_days or 0) > 0:
            cutoff = (
                datetime.now() - timedelta(days=int(inactive_days))
            ).strftime("%Y-%m-%d")
            where.append(
                "(COALESCE(s.last_purchase,'')='' OR date(s.last_purchase)<date(?))"
            )
            params.append(cutoff)
        if debt_filter == "open":
            where.append(
                "EXISTS(SELECT 1 FROM supplier_debts d "
                "WHERE d.supplier_id=s.id AND d.remaining_amount>0.0001)"
            )
        elif debt_filter == "overdue":
            where.append(
                "EXISTS(SELECT 1 FROM supplier_debts d "
                "WHERE d.supplier_id=s.id AND d.remaining_amount>0.0001 "
                "AND COALESCE(d.due_date,'')<>'' AND date(d.due_date)<date('now'))"
            )
        elif debt_filter == "none":
            where.append(
                "NOT EXISTS(SELECT 1 FROM supplier_debts d "
                "WHERE d.supplier_id=s.id AND d.remaining_amount>0.0001)"
            )

        sql = f"""
            SELECT s.*,
                   COALESCE((
                       SELECT SUM(d.remaining_amount)
                       FROM supplier_debts d
                       WHERE d.supplier_id=s.id
                   ),0) AS debt_remaining,
                   COALESCE((
                       SELECT SUM(
                           CASE WHEN d.remaining_amount>0
                                 AND COALESCE(d.due_date,'')<>''
                                 AND date(d.due_date)<date('now')
                                THEN d.remaining_amount ELSE 0 END
                       )
                       FROM supplier_debts d
                       WHERE d.supplier_id=s.id
                   ),0) AS overdue_amount
            FROM suppliers s
            WHERE {' AND '.join(where)}
            ORDER BY overdue_amount DESC, debt_remaining DESC,
                     total_purchase DESC, s.name
        """
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def get_supplier(supplier_id):
    _ensure_schema()
    _sync_supplier(supplier_id)
    conn = get_connection()
    try:
        _assign_missing_due_dates(conn)
        conn.commit()
        row = conn.execute(
            """
            SELECT s.*,
                   COALESCE((
                       SELECT SUM(d.remaining_amount)
                       FROM supplier_debts d WHERE d.supplier_id=s.id
                   ),0) AS debt_remaining,
                   COALESCE((
                       SELECT SUM(CASE WHEN d.remaining_amount>0
                         AND COALESCE(d.due_date,'')<>''
                         AND date(d.due_date)<date('now')
                         THEN d.remaining_amount ELSE 0 END)
                       FROM supplier_debts d WHERE d.supplier_id=s.id
                   ),0) AS overdue_amount
            FROM suppliers s WHERE s.id=?
            """,
            (int(supplier_id),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_supplier(
    name,
    phone="",
    address="",
    note="",
    email="",
    tax_code="",
    contact_person="",
    rating=3,
    payment_terms_days=30,
):
    _ensure_schema()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO suppliers(
                name, phone, address, note, email, tax_code,
                contact_person, rating, payment_terms_days, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(name or "").strip(),
                str(phone or "").strip(),
                str(address or "").strip(),
                str(note or "").strip(),
                str(email or "").strip(),
                str(tax_code or "").strip(),
                str(contact_person or "").strip(),
                max(1, min(5, int(rating or 3))),
                max(0, int(payment_terms_days or 0)),
                get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        supplier_id = int(cur.lastrowid)
        conn.execute(
            "UPDATE suppliers SET supplier_code=? WHERE id=?",
            (f"NCC{supplier_id:05d}", supplier_id),
        )
        conn.commit()
        return supplier_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_supplier(
    supplier_id,
    name,
    phone="",
    address="",
    note="",
    email="",
    tax_code="",
    contact_person="",
    rating=3,
    payment_terms_days=30,
):
    _ensure_schema()
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE suppliers SET
                name=?, phone=?, address=?, note=?, email=?, tax_code=?,
                contact_person=?, rating=?, payment_terms_days=?
            WHERE id=?
            """,
            (
                str(name or "").strip(),
                str(phone or "").strip(),
                str(address or "").strip(),
                str(note or "").strip(),
                str(email or "").strip(),
                str(tax_code or "").strip(),
                str(contact_person or "").strip(),
                max(1, min(5, int(rating or 3))),
                max(0, int(payment_terms_days or 0)),
                int(supplier_id),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def delete_supplier(supplier_id):
    _ensure_schema()
    conn = get_connection()
    try:
        purchases = int(
            conn.execute(
                "SELECT COUNT(*) FROM purchase_orders WHERE supplier_id=?",
                (int(supplier_id),),
            ).fetchone()[0]
            or 0
        )
        debts = int(
            conn.execute(
                "SELECT COUNT(*) FROM supplier_debts WHERE supplier_id=?",
                (int(supplier_id),),
            ).fetchone()[0]
            or 0
        )
        if purchases or debts:
            raise ValueError(
                "Nhà cung cấp đã có phiếu nhập hoặc công nợ nên không thể xóa. "
                "Hãy giữ lại hồ sơ để đối chiếu."
            )
        conn.execute("DELETE FROM suppliers WHERE id=?", (int(supplier_id),))
        conn.commit()
    finally:
        conn.close()


def supplier_stats():
    _ensure_schema()
    sync_all_suppliers()
    conn = get_connection()
    try:
        _assign_missing_due_dates(conn)
        conn.commit()
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(purchase_count),0) AS purchase_orders,
                   COALESCE(SUM(total_purchase),0) AS total_purchase,
                   COALESCE(AVG(rating),0) AS avg_rating
            FROM suppliers
            """
        ).fetchone()
        debt = conn.execute(
            """
            SELECT COALESCE(SUM(remaining_amount),0) AS remaining,
                   COALESCE(SUM(CASE WHEN remaining_amount>0
                     AND COALESCE(due_date,'')<>''
                     AND date(due_date)<date('now')
                     THEN remaining_amount ELSE 0 END),0) AS overdue
            FROM supplier_debts
            """
        ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "purchase_orders": int(row["purchase_orders"] or 0),
            "total_purchase": float(row["total_purchase"] or 0),
            "avg_rating": float(row["avg_rating"] or 0),
            "debt_remaining": float(debt["remaining"] or 0),
            "overdue": float(debt["overdue"] or 0),
        }
    finally:
        conn.close()


def supplier_purchase_history(supplier_id, limit=500):
    _ensure_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT id, purchase_number, total_amount, created_at
                FROM purchase_orders
                WHERE supplier_id=?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(supplier_id), int(limit)),
            ).fetchall()
        ]
    finally:
        conn.close()


def supplier_debt_history(supplier_id, limit=500):
    _ensure_schema()
    conn = get_connection()
    try:
        _assign_missing_due_dates(conn)
        conn.commit()
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT * FROM supplier_debts
                WHERE supplier_id=?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(supplier_id), int(limit)),
            ).fetchall()
        ]
    finally:
        conn.close()


def supplier_payment_history(supplier_id, limit=500):
    _ensure_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT p.*, d.purchase_number
                FROM supplier_debt_payments p
                LEFT JOIN supplier_debts d ON d.id=p.debt_id
                WHERE p.supplier_id=?
                ORDER BY p.id DESC
                LIMIT ?
                """,
                (int(supplier_id), int(limit)),
            ).fetchall()
        ]
    finally:
        conn.close()


def export_suppliers_excel(suppliers, output_path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Nha cung cap"
    headers = [
        "STT", "Mã NCC", "Tên nhà cung cấp", "Người liên hệ",
        "Số điện thoại", "Email", "Mã số thuế", "Địa chỉ",
        "Đánh giá", "Hạn thanh toán (ngày)", "Số phiếu nhập",
        "Tổng đã nhập", "Công nợ còn lại", "Nợ quá hạn",
        "Lần nhập cuối", "Ghi chú",
    ]
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws.cell(1, 1, "DANH SÁCH NHÀ CUNG CẤP")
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

    for index, supplier in enumerate(suppliers, 1):
        values = [
            index,
            supplier.get("supplier_code", ""),
            supplier.get("name", ""),
            supplier.get("contact_person", ""),
            supplier.get("phone", ""),
            supplier.get("email", ""),
            supplier.get("tax_code", ""),
            supplier.get("address", ""),
            supplier.get("rating", 3),
            supplier.get("payment_terms_days", 30),
            supplier.get("purchase_count", 0),
            supplier.get("total_purchase", 0),
            supplier.get("debt_remaining", 0),
            supplier.get("overdue_amount", 0),
            supplier.get("last_purchase", ""),
            supplier.get("note", ""),
        ]
        row = index + 3
        for col, value in enumerate(values, 1):
            cell = ws.cell(row, col, value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        for col in (12, 13, 14):
            ws.cell(row, col).number_format = '#,##0 "đ"'

    widths = [7, 14, 26, 20, 16, 24, 16, 30, 10, 19, 14, 18, 18, 18, 20, 35]
    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:P{max(3, ws.max_row)}"
    ws.sheet_view.showGridLines = False
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
