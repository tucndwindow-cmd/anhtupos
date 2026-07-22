from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

from database import get_connection


BOOK_S1A = "S1a-HKD"
BOOK_S2A = "S2a-HKD"

DEFAULT_PROFILE = {
    "business_name": "",
    "address": "",
    "tax_code": "",
    "representative": "",
    "currency": "VND",
    "book_type": BOOK_S2A,
    "industry_group": "Phân phối, cung cấp hàng hóa",
    "vat_rate": 1.0,
    "pit_rate": 0.5,
    "preparer_name": "",
    "owner_name": "",
    "signing_place": "",
}


def _ensure_schema(conn=None) -> None:
    """Schema được quản lý tập trung bởi core.migrations."""
    return None

def get_profile() -> dict:
    _ensure_schema()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM hkd_accounting_profile WHERE id=1"
        ).fetchone()
        result = dict(DEFAULT_PROFILE)
        if row:
            result.update(dict(row))
        return result
    finally:
        conn.close()


def save_profile(data: dict) -> None:
    _ensure_schema()
    book_type = str(data.get("book_type") or BOOK_S2A)
    if book_type not in (BOOK_S1A, BOOK_S2A):
        raise ValueError("Mẫu sổ không hợp lệ.")
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE hkd_accounting_profile SET
                business_name=?, address=?, tax_code=?, representative=?,
                currency=?, book_type=?, industry_group=?,
                vat_rate=?, pit_rate=?, preparer_name=?,
                owner_name=?, signing_place=?, updated_at=?
            WHERE id=1
            """,
            (
                str(data.get("business_name") or "").strip(),
                str(data.get("address") or "").strip(),
                str(data.get("tax_code") or "").strip(),
                str(data.get("representative") or "").strip(),
                str(data.get("currency") or "VND").strip(),
                book_type,
                str(data.get("industry_group") or "").strip(),
                float(data.get("vat_rate") or 0),
                float(data.get("pit_rate") or 0),
                str(data.get("preparer_name") or "").strip(),
                str(data.get("owner_name") or "").strip(),
                str(data.get("signing_place") or "").strip(),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_adjustment(
    book_date: str,
    description: str,
    amount: float,
    document_no: str = "",
    industry_group: str = "",
    note: str = "",
    created_by: str = "",
) -> int:
    _ensure_schema()
    description = str(description or "").strip()
    if not description:
        raise ValueError("Bạn phải nhập diễn giải.")
    amount = float(amount or 0)
    if amount == 0:
        raise ValueError("Số tiền điều chỉnh phải khác 0.")
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO hkd_accounting_adjustments(
                book_date, document_no, description, amount,
                industry_group, note, created_by, created_at
            ) VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                book_date,
                str(document_no or "").strip(),
                description,
                amount,
                str(industry_group or "").strip(),
                str(note or "").strip(),
                str(created_by or "").strip(),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_adjustment(adjustment_id: int) -> None:
    _ensure_schema()
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM hkd_accounting_adjustments WHERE id=?",
            (int(adjustment_id),),
        )
        conn.commit()
    finally:
        conn.close()


def _completed_sale_items(start_date: str, end_date: str) -> list[dict]:
    """Return item-level revenue reconciled to each invoice's net revenue.

    Revenue for each product line is allocated proportionally after invoice
    discounts, then reduced by the exact refund amount of that sale item.
    This keeps the sum of detail rows equal to sales.total_amount minus
    returned_amount for the selected period.
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                s.id AS sale_id,
                s.invoice_number,
                s.created_at,
                s.customer_name,
                COALESCE(s.total_amount, 0) AS invoice_total,
                COALESCE(s.returned_amount, 0) AS invoice_returned,
                COALESCE(s.status, 'completed') AS status,
                si.id AS sale_item_id,
                si.product_id,
                COALESCE(si.product_name, p.name, 'Sản phẩm') AS product_name,
                COALESCE(si.sku, p.sku, '') AS sku,
                COALESCE(si.quantity, 0) AS quantity,
                COALESCE(si.sale_unit, p.unit, '') AS sale_unit,
                COALESCE(si.unit_price, 0) AS unit_price,
                COALESCE(si.subtotal, si.quantity * si.unit_price, 0) AS subtotal,
                COALESCE(p.category, 'Khác') AS product_category,
                COALESCE((
                    SELECT SUM(sri.refund_amount)
                    FROM sales_return_items sri
                    JOIN sales_returns sr ON sr.id = sri.return_id
                    WHERE sri.sale_item_id = si.id
                      AND sr.sale_id = s.id
                ), 0) AS returned_amount,
                COALESCE((
                    SELECT SUM(si2.subtotal)
                    FROM sale_items si2
                    WHERE si2.sale_id = s.id
                ), 0) AS invoice_items_gross
            FROM sales s
            JOIN sale_items si ON si.sale_id = s.id
            LEFT JOIN products p ON p.id = si.product_id
            WHERE date(s.created_at) BETWEEN ? AND ?
              AND lower(COALESCE(s.status, 'completed')) NOT IN
                  ('cancelled', 'deleted', 'draft', 'held', 'pending')
            ORDER BY s.created_at, s.id, si.id
            """,
            (start_date, end_date),
        ).fetchall()

        result = []
        for row in rows:
            item = dict(row)
            gross_total = float(item.get("invoice_items_gross") or 0)
            line_gross = float(item.get("subtotal") or 0)
            invoice_total = float(item.get("invoice_total") or 0)
            allocated_after_discount = (
                invoice_total * line_gross / gross_total
                if gross_total > 0
                else line_gross
            )
            exact_refund = float(item.get("returned_amount") or 0)
            item["net_amount"] = max(allocated_after_discount - exact_refund, 0.0)
            item["net_quantity"] = max(float(item.get("quantity") or 0), 0.0)
            result.append(item)
        return result
    finally:
        conn.close()

def _adjustments(start_date: str, end_date: str) -> list[dict]:
    _ensure_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT * FROM hkd_accounting_adjustments
                WHERE date(book_date) BETWEEN ? AND ?
                ORDER BY book_date, id
                """,
                (start_date, end_date),
            ).fetchall()
        ]
    finally:
        conn.close()


def list_book_entries(
    start_date: str,
    end_date: str,
    book_type: str | None = None,
) -> list[dict]:
    profile = get_profile()
    book_type = book_type or profile.get("book_type") or BOOK_S2A
    default_industry = (
        profile.get("industry_group")
        or "Phân phối, cung cấp hàng hóa"
    )
    vat_rate = float(profile.get("vat_rate") or 0)
    pit_rate = float(profile.get("pit_rate") or 0)

    items = _completed_sale_items(start_date, end_date)
    adjustments = _adjustments(start_date, end_date)

    if book_type == BOOK_S1A:
        daily: dict[str, float] = {}
        for item in items:
            day = str(item.get("created_at") or "")[:10]
            daily[day] = daily.get(day, 0.0) + float(item.get("net_amount") or 0)
        for row in adjustments:
            day = str(row.get("book_date") or "")[:10]
            daily[day] = daily.get(day, 0.0) + float(row.get("amount") or 0)

        return [
            {
                "source": "summary",
                "book_date": day,
                "document_no": "",
                "description": "Doanh thu bán hàng hóa, dịch vụ trong ngày",
                "industry_group": default_industry,
                "amount": amount,
                "vat_rate": 0.0,
                "pit_rate": 0.0,
                "vat_estimate": 0.0,
                "pit_estimate": 0.0,
            }
            for day, amount in sorted(daily.items())
        ]

    entries = []
    for item in items:
        amount = float(item.get("net_amount") or 0)
        if amount <= 0:
            continue
        quantity = float(item.get("quantity") or 0)
        unit = str(item.get("sale_unit") or "").strip()
        product_name = str(item.get("product_name") or "Sản phẩm")
        qty_text = f"{quantity:g}" if quantity else ""
        description = product_name
        if qty_text:
            description += f" × {qty_text}"
            if unit:
                description += f" {unit}"

        # Product category is used as a practical subgroup label while the
        # configured industry remains the official tax-rate group.
        category = str(item.get("product_category") or "").strip()
        industry = default_industry
        if category and category.lower() not in ("khác", "other"):
            industry = f"{default_industry} - {category}"

        entries.append(
            {
                "source": "sale_item",
                "source_id": int(item["sale_item_id"]),
                "sale_id": int(item["sale_id"]),
                "book_date": str(item.get("created_at") or "")[:10],
                "document_no": str(item.get("invoice_number") or ""),
                "sku": str(item.get("sku") or ""),
                "product_name": product_name,
                "quantity": quantity,
                "sale_unit": unit,
                "description": description,
                "industry_group": industry,
                "amount": amount,
                "vat_rate": vat_rate,
                "pit_rate": pit_rate,
                "vat_estimate": amount * vat_rate / 100.0,
                "pit_estimate": amount * pit_rate / 100.0,
            }
        )

    for row in adjustments:
        amount = float(row.get("amount") or 0)
        industry = str(row.get("industry_group") or default_industry)
        entries.append(
            {
                "source": "adjustment",
                "source_id": int(row["id"]),
                "book_date": str(row.get("book_date") or "")[:10],
                "document_no": str(row.get("document_no") or ""),
                "sku": "",
                "product_name": "",
                "quantity": 0,
                "sale_unit": "",
                "description": str(row.get("description") or ""),
                "industry_group": industry,
                "amount": amount,
                "vat_rate": vat_rate,
                "pit_rate": pit_rate,
                "vat_estimate": amount * vat_rate / 100.0,
                "pit_estimate": amount * pit_rate / 100.0,
                "note": str(row.get("note") or ""),
            }
        )

    entries.sort(
        key=lambda item: (
            item.get("industry_group", ""),
            item.get("book_date", ""),
            item.get("document_no", ""),
            item.get("source_id", 0),
        )
    )
    return entries


def group_s2a_entries(entries: Iterable[dict]) -> list[dict]:
    groups: dict[tuple, dict] = {}
    for entry in entries:
        key = (
            str(entry.get("industry_group") or ""),
            float(entry.get("vat_rate") or 0),
            float(entry.get("pit_rate") or 0),
        )
        if key not in groups:
            groups[key] = {
                "industry_group": key[0],
                "vat_rate": key[1],
                "pit_rate": key[2],
                "entries": [],
            }
        groups[key]["entries"].append(entry)

    result = []
    for group in groups.values():
        revenue = sum(float(e.get("amount") or 0) for e in group["entries"])
        group["revenue"] = revenue
        group["vat_amount"] = revenue * group["vat_rate"] / 100.0
        group["pit_amount"] = revenue * group["pit_rate"] / 100.0
        result.append(group)
    result.sort(key=lambda g: (g["industry_group"], g["vat_rate"], g["pit_rate"]))
    return result


def book_summary(entries: Iterable[dict]) -> dict:
    rows = list(entries)
    revenue = sum(float(row.get("amount") or 0) for row in rows)
    vat = sum(float(row.get("vat_estimate") or 0) for row in rows)
    pit = sum(float(row.get("pit_estimate") or 0) for row in rows)
    return {
        "rows": len(rows),
        "revenue": revenue,
        "vat_estimate": vat,
        "pit_estimate": pit,
        "tax_estimate": vat + pit,
    }

def locked_period_for_date(book_date: str) -> dict | None:
    """Return the locked accounting period containing book_date."""
    _ensure_schema()
    day = str(book_date or "")[:10]
    if not day:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT book_type, period_start, period_end,
                   locked_by, locked_at
            FROM hkd_accounting_period_locks
            WHERE ? BETWEEN period_start AND period_end
            ORDER BY locked_at DESC
            LIMIT 1
            """,
            (day,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def locked_period_overlapping(start_date: str, end_date: str) -> dict | None:
    """Return a locked accounting period overlapping the supplied range."""
    _ensure_schema()
    start = str(start_date or "")[:10]
    end = str(end_date or "")[:10]
    if not start or not end:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT book_type, period_start, period_end,
                   locked_by, locked_at
            FROM hkd_accounting_period_locks
            WHERE period_start <= ? AND period_end >= ?
            ORDER BY locked_at DESC
            LIMIT 1
            """,
            (end, start),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def assert_accounting_date_open(book_date: str, action: str = "thay đổi dữ liệu") -> None:
    locked = locked_period_for_date(book_date)
    if locked:
        raise PermissionError(
            f"Không thể {action}: ngày {str(book_date)[:10]} thuộc kỳ kế toán "
            f"đã khóa {locked['period_start']} → {locked['period_end']} "
            f"({locked['book_type']}). Hãy mở khóa kỳ tại Sổ kế toán HKD trước."
        )


def assert_accounting_range_open(
    start_date: str,
    end_date: str,
    action: str = "thay đổi dữ liệu",
) -> None:
    locked = locked_period_overlapping(start_date, end_date)
    if locked:
        raise PermissionError(
            f"Không thể {action}: khoảng ngày {start_date} → {end_date} "
            f"giao với kỳ kế toán đã khóa {locked['period_start']} → "
            f"{locked['period_end']} ({locked['book_type']}). "
            "Hãy mở khóa kỳ tại Sổ kế toán HKD trước."
        )


def sale_book_date(invoice_id: int) -> str:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT created_at FROM sales WHERE id=?",
            (int(invoice_id),),
        ).fetchone()
        if not row:
            raise ValueError("Không tìm thấy hóa đơn.")
        return str(row["created_at"] or "")[:10]
    finally:
        conn.close()


def purchase_book_date(purchase_id: int) -> str:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT created_at FROM purchase_orders WHERE id=?",
            (int(purchase_id),),
        ).fetchone()
        if not row:
            raise ValueError("Không tìm thấy phiếu nhập.")
        return str(row["created_at"] or "")[:10]
    finally:
        conn.close()


def is_period_locked(book_type: str, start_date: str, end_date: str) -> bool:
    _ensure_schema()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT 1 FROM hkd_accounting_period_locks
            WHERE book_type=? AND period_start=? AND period_end=?
            """,
            (book_type, start_date, end_date),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def lock_period(
    book_type: str,
    start_date: str,
    end_date: str,
    locked_by: str = "",
) -> None:
    _ensure_schema()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO hkd_accounting_period_locks(
                book_type, period_start, period_end, locked_by, locked_at
            ) VALUES(?,?,?,?,?)
            """,
            (
                book_type,
                start_date,
                end_date,
                locked_by,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        try:
            from services.activity_service import log_activity
            log_activity(
                "Khóa kỳ kế toán",
                f"{book_type}: {start_date} → {end_date}",
                "accounting_lock",
                "hkd_period",
                f"{book_type}:{start_date}:{end_date}",
                after={"locked_by": locked_by},
            )
        except Exception:
            pass
    finally:
        conn.close()


def unlock_period(book_type: str, start_date: str, end_date: str) -> None:
    _ensure_schema()
    conn = get_connection()
    try:
        conn.execute(
            """
            DELETE FROM hkd_accounting_period_locks
            WHERE book_type=? AND period_start=? AND period_end=?
            """,
            (book_type, start_date, end_date),
        )
        conn.commit()
        try:
            from services.activity_service import log_activity
            log_activity(
                "Mở khóa kỳ kế toán",
                f"{book_type}: {start_date} → {end_date}",
                "accounting_unlock",
                "hkd_period",
                f"{book_type}:{start_date}:{end_date}",
            )
        except Exception:
            pass
    finally:
        conn.close()


def _period_label(start_date: str, end_date: str) -> str:
    if start_date[:7] == end_date[:7]:
        year, month = start_date[:7].split("-")
        return f"Tháng {int(month)}/{year}"
    return f"Từ ngày {start_date} đến ngày {end_date}"


def _signature_date_line(profile: dict, end_date: str) -> str:
    try:
        year, month, day = [int(part) for part in end_date.split("-")]
        place = str(profile.get("signing_place") or "").strip()
        prefix = f"{place}, " if place else ""
        return f"{prefix}ngày {day:02d} tháng {month:02d} năm {year}"
    except Exception:
        return str(profile.get("signing_place") or "").strip()


def export_book_excel(
    output_path: str,
    entries: list[dict],
    profile: dict,
    book_type: str,
    start_date: str,
    end_date: str,
) -> str:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = book_type
    ws.sheet_view.showGridLines = False

    thin = Side(style="thin", color="000000")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    red = "FF0000"
    black = "000000"

    if book_type == BOOK_S1A:
        max_col = 3
        title = "SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ"
        model = "Mẫu số S1a-HKD"
        headers = ["Ngày, tháng ghi sổ", "Diễn giải", "Số tiền"]
        symbols = ["A", "B", "1"]
    else:
        max_col = 4
        title = "SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ"
        model = "Mẫu số S2a-HKD"
        headers = ["Số hiệu", "Ngày, tháng", "Diễn giải", "Số tiền"]
        symbols = ["A", "B", "C", "1"]

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=2)
    ws["A1"] = "HỘ, CÁ NHÂN KINH DOANH:"
    ws["A1"].font = Font(bold=True)
    ws["C1"] = model
    ws["C1"].font = Font(bold=True)
    ws["C1"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=2)
    ws["A2"] = f"Địa chỉ: {profile.get('address', '')}"
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=2)
    ws["A3"] = f"Mã số thuế: {profile.get('tax_code', '')}"

    if max_col >= 4:
        ws.merge_cells(start_row=1, start_column=3, end_row=1, end_column=4)
        ws.merge_cells(start_row=2, start_column=3, end_row=3, end_column=4)
        ws["C2"] = (
            "(Kèm theo Thông tư số 152/2025/TT-BTC ngày 31 tháng 12 năm 2025 "
            "của Bộ trưởng Bộ Tài chính)"
        )
        ws["C2"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws["C2"].font = Font(italic=True, size=9)

    ws.merge_cells(start_row=5, start_column=1, end_row=5, end_column=max_col)
    ws["A5"] = title
    ws["A5"].font = Font(bold=True, size=14)
    ws["A5"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=6, start_column=1, end_row=6, end_column=max_col)
    ws["A6"] = f"Địa điểm kinh doanh: {profile.get('address', '')}"
    ws["A6"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=7, start_column=1, end_row=7, end_column=max_col)
    ws["A7"] = f"Kỳ kê khai: {_period_label(start_date, end_date)}"
    ws["A7"].alignment = Alignment(horizontal="center")

    ws.cell(8, max_col, "Đơn vị tính: Đồng")
    ws.cell(8, max_col).font = Font(italic=True)
    ws.cell(8, max_col).alignment = Alignment(horizontal="right")

    header_row = 9
    if book_type == BOOK_S2A:
        ws.merge_cells(start_row=header_row, start_column=1, end_row=header_row, end_column=2)
        ws.cell(header_row, 1, "Chứng từ")
        ws.cell(header_row, 3, "Diễn giải")
        ws.cell(header_row, 4, "Số tiền")
        for c in range(1, 5):
            ws.cell(header_row, c).border = border
            ws.cell(header_row, c).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(header_row, c).font = Font(bold=True)

        subheader = header_row + 1
        for col, value in enumerate(headers, 1):
            ws.cell(subheader, col, value)
            ws.cell(subheader, col).border = border
            ws.cell(subheader, col).alignment = Alignment(horizontal="center")
            ws.cell(subheader, col).font = Font(bold=True)

        symbol_row = header_row + 2
        for col, value in enumerate(symbols, 1):
            ws.cell(symbol_row, col, value)
            ws.cell(symbol_row, col).border = border
            ws.cell(symbol_row, col).alignment = Alignment(horizontal="center")
            ws.cell(symbol_row, col).font = Font(italic=True)
        row = symbol_row + 1

        grand_vat = 0.0
        grand_pit = 0.0
        groups = group_s2a_entries(entries)
        for group_index, group in enumerate(groups, 1):
            ws.cell(row, 3, f"{group_index}. Ngành nghề: {group['industry_group']}")
            ws.cell(row, 3).font = Font(bold=True)
            for col in range(1, 5):
                ws.cell(row, col).border = border
            row += 1

            previous_doc = None
            previous_date = None
            for entry in group["entries"]:
                doc = str(entry.get("document_no") or "")
                day = str(entry.get("book_date") or "")
                same_document = doc == previous_doc and day == previous_date
                ws.cell(row, 1, "" if same_document else doc)
                ws.cell(row, 2, "" if same_document else day)
                ws.cell(row, 3, str(entry.get("description") or ""))
                ws.cell(row, 4, float(entry.get("amount") or 0))
                ws.cell(row, 4).number_format = '#,##0'
                for col in range(1, 5):
                    ws.cell(row, col).border = border
                    ws.cell(row, col).alignment = Alignment(
                        vertical="top",
                        wrap_text=True,
                        horizontal="right" if col == 4 else "left",
                    )
                previous_doc, previous_date = doc, day
                row += 1

            ws.cell(row, 3, f"Tổng cộng ({group_index})")
            ws.cell(row, 4, group["revenue"])
            ws.cell(row + 1, 3, f"Thuế GTGT ({group['vat_rate']:g}%)")
            ws.cell(row + 1, 4, group["vat_amount"])
            ws.cell(row + 2, 3, f"Thuế TNCN ({group['pit_rate']:g}%)")
            ws.cell(row + 2, 4, group["pit_amount"])
            for summary_row in range(row, row + 3):
                ws.cell(summary_row, 3).font = Font(bold=True)
                ws.cell(summary_row, 4).font = Font(bold=True, color=red)
                ws.cell(summary_row, 4).number_format = '#,##0'
                for col in range(1, 5):
                    ws.cell(summary_row, col).border = border
            grand_vat += group["vat_amount"]
            grand_pit += group["pit_amount"]
            row += 3

        ws.cell(row, 3, "Tổng số thuế GTGT phải nộp")
        ws.cell(row, 4, grand_vat)
        ws.cell(row + 1, 3, "Tổng số thuế TNCN phải nộp")
        ws.cell(row + 1, 4, grand_pit)
        for summary_row in (row, row + 1):
            ws.cell(summary_row, 3).font = Font(bold=True)
            ws.cell(summary_row, 4).font = Font(bold=True, color=red)
            ws.cell(summary_row, 4).number_format = '#,##0'
            for col in range(1, 5):
                ws.cell(summary_row, col).border = border
    else:
        for col, value in enumerate(headers, 1):
            ws.cell(header_row, col, value)
            ws.cell(header_row, col).border = border
            ws.cell(header_row, col).font = Font(bold=True)
            ws.cell(header_row, col).alignment = Alignment(horizontal="center")
        symbol_row = header_row + 1
        for col, value in enumerate(symbols, 1):
            ws.cell(symbol_row, col, value)
            ws.cell(symbol_row, col).border = border
            ws.cell(symbol_row, col).alignment = Alignment(horizontal="center")
            ws.cell(symbol_row, col).font = Font(italic=True)
        row = symbol_row + 1
        for entry in entries:
            ws.cell(row, 1, entry.get("book_date", ""))
            ws.cell(row, 2, entry.get("description", ""))
            ws.cell(row, 3, float(entry.get("amount") or 0))
            ws.cell(row, 3).number_format = '#,##0'
            for col in range(1, 4):
                ws.cell(row, col).border = border
                ws.cell(row, col).alignment = Alignment(vertical="top", wrap_text=True)
            row += 1
        ws.cell(row, 2, "Tổng cộng")
        ws.cell(row, 3, sum(float(e.get("amount") or 0) for e in entries))
        ws.cell(row, 2).font = Font(bold=True)
        ws.cell(row, 3).font = Font(bold=True)
        ws.cell(row, 3).number_format = '#,##0'
        for col in range(1, 4):
            ws.cell(row, col).border = border

    widths = [18, 18, 52, 20] if book_type == BOOK_S2A else [20, 65, 22]
    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A12" if book_type == BOOK_S2A else "A11"
    ws.page_setup.orientation = "landscape" if book_type == BOOK_S2A else "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_margins.left = 0.3
    ws.page_margins.right = 0.3

    signature_row = ws.max_row + 3
    date_line = _signature_date_line(profile, end_date)
    if max_col == 4:
        ws.merge_cells(
            start_row=signature_row, start_column=3,
            end_row=signature_row, end_column=4
        )
        ws.cell(signature_row, 3, date_line)
        ws.cell(signature_row, 3).alignment = Alignment(horizontal="center")

        ws.merge_cells(
            start_row=signature_row + 1, start_column=1,
            end_row=signature_row + 1, end_column=2
        )
        ws.merge_cells(
            start_row=signature_row + 1, start_column=3,
            end_row=signature_row + 1, end_column=4
        )
        ws.cell(signature_row + 1, 1, "Người lập biểu")
        ws.cell(signature_row + 1, 3, "Chủ hộ kinh doanh")
        ws.cell(signature_row + 1, 1).font = Font(bold=True)
        ws.cell(signature_row + 1, 3).font = Font(bold=True)
        ws.cell(signature_row + 1, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 1, 3).alignment = Alignment(horizontal="center")

        ws.merge_cells(
            start_row=signature_row + 2, start_column=1,
            end_row=signature_row + 2, end_column=2
        )
        ws.merge_cells(
            start_row=signature_row + 2, start_column=3,
            end_row=signature_row + 2, end_column=4
        )
        ws.cell(signature_row + 2, 1, "(Ký, ghi rõ họ tên)")
        ws.cell(signature_row + 2, 3, "(Ký, ghi rõ họ tên)")
        ws.cell(signature_row + 2, 1).font = Font(italic=True)
        ws.cell(signature_row + 2, 3).font = Font(italic=True)
        ws.cell(signature_row + 2, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 2, 3).alignment = Alignment(horizontal="center")

        ws.merge_cells(
            start_row=signature_row + 6, start_column=1,
            end_row=signature_row + 6, end_column=2
        )
        ws.merge_cells(
            start_row=signature_row + 6, start_column=3,
            end_row=signature_row + 6, end_column=4
        )
        ws.cell(
            signature_row + 6, 1,
            profile.get("preparer_name", "")
        )
        ws.cell(
            signature_row + 6, 3,
            profile.get("owner_name", "") or profile.get("representative", "")
        )
        ws.cell(signature_row + 6, 1).font = Font(bold=True)
        ws.cell(signature_row + 6, 3).font = Font(bold=True)
        ws.cell(signature_row + 6, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 6, 3).alignment = Alignment(horizontal="center")
    else:
        ws.merge_cells(
            start_row=signature_row, start_column=2,
            end_row=signature_row, end_column=3
        )
        ws.cell(signature_row, 2, date_line)
        ws.cell(signature_row, 2).alignment = Alignment(horizontal="center")

        ws.cell(signature_row + 1, 1, "Người lập biểu")
        ws.merge_cells(
            start_row=signature_row + 1, start_column=2,
            end_row=signature_row + 1, end_column=3
        )
        ws.cell(signature_row + 1, 2, "Chủ hộ kinh doanh")
        ws.cell(signature_row + 1, 1).font = Font(bold=True)
        ws.cell(signature_row + 1, 2).font = Font(bold=True)
        ws.cell(signature_row + 1, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 1, 2).alignment = Alignment(horizontal="center")

        ws.cell(signature_row + 2, 1, "(Ký, ghi rõ họ tên)")
        ws.merge_cells(
            start_row=signature_row + 2, start_column=2,
            end_row=signature_row + 2, end_column=3
        )
        ws.cell(signature_row + 2, 2, "(Ký, ghi rõ họ tên)")
        ws.cell(signature_row + 2, 1).font = Font(italic=True)
        ws.cell(signature_row + 2, 2).font = Font(italic=True)
        ws.cell(signature_row + 2, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 2, 2).alignment = Alignment(horizontal="center")

        ws.cell(signature_row + 6, 1, profile.get("preparer_name", ""))
        ws.merge_cells(
            start_row=signature_row + 6, start_column=2,
            end_row=signature_row + 6, end_column=3
        )
        ws.cell(
            signature_row + 6, 2,
            profile.get("owner_name", "") or profile.get("representative", "")
        )
        ws.cell(signature_row + 6, 1).font = Font(bold=True)
        ws.cell(signature_row + 6, 2).font = Font(bold=True)
        ws.cell(signature_row + 6, 1).alignment = Alignment(horizontal="center")
        ws.cell(signature_row + 6, 2).alignment = Alignment(horizontal="center")

    ws.print_title_rows = "1:11" if book_type == BOOK_S2A else "1:10"
    ws.oddFooter.center.text = "Trang &P / &N"
    ws.oddFooter.right.text = "AN TU POS"
    ws.print_area = f"A1:{get_column_letter(max_col)}{ws.max_row}"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


def export_book_pdf(
    output_path: str,
    entries: list[dict],
    profile: dict,
    book_type: str,
    start_date: str,
    end_date: str,
) -> str:
    # PDF mirrors the legal columns; Excel remains the closest representation
    # of the official accounting-book form.
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_name = "Helvetica"
    font_bold = "Helvetica-Bold"
    for regular_name, bold_name, regular_path, bold_path in [
        ("Arial", "Arial-Bold", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        ("DejaVu", "DejaVu-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]:
        if Path(regular_path).exists() and Path(bold_path).exists():
            try:
                pdfmetrics.registerFont(TTFont(regular_name, regular_path))
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
                font_name, font_bold = regular_name, bold_name
                break
            except Exception:
                pass

    page_size = A4 if book_type == BOOK_S1A else landscape(A4)
    doc = SimpleDocTemplate(
        output_path, pagesize=page_size,
        leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=10 * mm, bottomMargin=10 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title", parent=styles["Title"], fontName=font_bold,
        fontSize=13, alignment=TA_CENTER, leading=16,
    )
    normal = ParagraphStyle(
        "NormalVN", parent=styles["BodyText"], fontName=font_name,
        fontSize=8, leading=10,
    )
    story = [
        Paragraph(f"Mẫu số {book_type}", normal),
        Paragraph("SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ", title_style),
        Paragraph(f"Hộ/cá nhân kinh doanh: {profile.get('business_name', '')}", normal),
        Paragraph(f"Mã số thuế: {profile.get('tax_code', '')}", normal),
        Paragraph(f"Địa chỉ: {profile.get('address', '')}", normal),
        Paragraph(f"Kỳ kê khai: {_period_label(start_date, end_date)}", normal),
        Spacer(1, 4 * mm),
    ]

    if book_type == BOOK_S1A:
        data = [["Ngày ghi sổ", "Diễn giải", "Số tiền"]]
        for entry in entries:
            data.append([
                entry.get("book_date", ""),
                Paragraph(str(entry.get("description", "")), normal),
                f"{float(entry.get('amount') or 0):,.0f}",
            ])
        data.append(["", "Tổng cộng", f"{sum(float(e.get('amount') or 0) for e in entries):,.0f}"])
        widths = [35 * mm, 115 * mm, 35 * mm]
    else:
        data = [["Số hiệu", "Ngày, tháng", "Diễn giải", "Số tiền"]]
        grand_vat = grand_pit = 0.0
        for index, group in enumerate(group_s2a_entries(entries), 1):
            data.append(["", "", Paragraph(f"<b>{index}. Ngành nghề: {group['industry_group']}</b>", normal), ""])
            prev = (None, None)
            for entry in group["entries"]:
                current = (entry.get("document_no", ""), entry.get("book_date", ""))
                same = current == prev
                data.append([
                    "" if same else current[0],
                    "" if same else current[1],
                    Paragraph(str(entry.get("description", "")), normal),
                    f"{float(entry.get('amount') or 0):,.0f}",
                ])
                prev = current
            data.append(["", "", f"Tổng cộng ({index})", f"{group['revenue']:,.0f}"])
            data.append(["", "", f"Thuế GTGT ({group['vat_rate']:g}%)", f"{group['vat_amount']:,.0f}"])
            data.append(["", "", f"Thuế TNCN ({group['pit_rate']:g}%)", f"{group['pit_amount']:,.0f}"])
            grand_vat += group["vat_amount"]
            grand_pit += group["pit_amount"]
        data.append(["", "", "Tổng số thuế GTGT phải nộp", f"{grand_vat:,.0f}"])
        data.append(["", "", "Tổng số thuế TNCN phải nộp", f"{grand_pit:,.0f}"])
        widths = [35 * mm, 30 * mm, 145 * mm, 38 * mm]

    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTNAME", (0, 0), (-1, 0), font_bold),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DBEAFE")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.black),
        ("ALIGN", (-1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    story.append(Spacer(1, 8 * mm))

    signature_data = [
        ["", _signature_date_line(profile, end_date)],
        ["Người lập biểu", "Chủ hộ kinh doanh"],
        ["(Ký, ghi rõ họ tên)", "(Ký, ghi rõ họ tên)"],
        ["", ""],
        ["", ""],
        [
            profile.get("preparer_name", ""),
            profile.get("owner_name", "") or profile.get("representative", ""),
        ],
    ]
    signature_table = Table(
        signature_data,
        colWidths=[page_size[0] * 0.42, page_size[0] * 0.42],
    )
    signature_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTNAME", (0, 1), (-1, 1), font_bold),
        ("FONTNAME", (0, 5), (-1, 5), font_bold),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(signature_table)

    def _page_number(canvas, document):
        canvas.saveState()
        canvas.setFont(font_name, 8)
        canvas.drawCentredString(
            page_size[0] / 2,
            6 * mm,
            f"Trang {document.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_page_number, onLaterPages=_page_number)
    return output_path
