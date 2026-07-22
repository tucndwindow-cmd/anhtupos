from __future__ import annotations

from pathlib import Path
from datetime import datetime

from database import (
    search_invoices,
    search_invoices_products,
    get_sale_items,
    delete_invoices_by_date,
    get_sale_return_summary,
    get_sale_returns,
    create_sale_return,
)


def list_invoices(keyword: str = ""):
    keyword = (keyword or "").strip()
    if keyword:
        return search_invoices_products(keyword)
    return search_invoices("")


def filter_invoices_by_date(start_date: str = "", end_date: str = "", keyword: str = ""):
    invoices = list_invoices(keyword)
    start_date = (start_date or "").strip()
    end_date = (end_date or "").strip()
    if not start_date and not end_date:
        return invoices
    result = []
    for inv in invoices:
        day = str(inv.get("created_at", ""))[:10]
        if start_date and day < start_date:
            continue
        if end_date and day > end_date:
            continue
        result.append(inv)
    return result


def invoice_items(invoice_id: int):
    return get_sale_items(invoice_id)


def remove_invoices_by_range(start_date: str, end_date: str):
    from services.auth_service import has_permission
    from services.hkd_accounting_service import assert_accounting_range_open
    if not has_permission("delete_invoice"):
        raise PermissionError("Chỉ Admin mới được xóa hóa đơn.")
    assert_accounting_range_open(
        start_date,
        end_date,
        "xóa hóa đơn trong khoảng ngày",
    )
    delete_invoices_by_date(start_date, end_date)
    from services.activity_service import log_activity
    log_activity("Xóa hóa đơn theo khoảng ngày", f"{start_date} → {end_date}", "invoice", "sale_range", f"{start_date}:{end_date}")


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


def export_invoice_items_excel(invoices, output_path: str):
    """Export detailed invoice rows to Excel.

    One product line in an invoice becomes one Excel row.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Hoa don"

    headers = [
        "STT",
        "Thời gian bán",
        "Mã hóa đơn",
        "Khách hàng",
        "Tên sản phẩm",
        "Số lượng",
        "Đơn vị",
        "Đơn giá",
        "Thành tiền",
        "Thanh toán",
    ]

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    title = ws.cell(1, 1)
    title.value = "BÁO CÁO CHI TIẾT HÓA ĐƠN BÁN HÀNG"
    title.font = Font(size=16, bold=True, color="FFFFFF")
    title.fill = PatternFill(fill_type="solid", fgColor="1E40AF")
    title.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    subtitle = ws.cell(2, 1)
    subtitle.value = f"Ngày xuất: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    subtitle.font = Font(italic=True, color="64748B")

    header_row = 4
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill(fill_type="solid", fgColor="DBEAFE")
    header_font = Font(bold=True, color="0F172A")

    for col, text in enumerate(headers, 1):
        cell = ws.cell(header_row, col, text)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center")

    row = header_row + 1
    stt = 1
    total_qty = 0.0
    total_amount = 0.0
    invoice_numbers = set()

    for inv in invoices:
        invoice_numbers.add(inv.get("invoice_number", ""))
        items = invoice_items(inv["id"])
        for item in items:
            qty = float(item.get("quantity", 0) or 0)
            subtotal = float(item.get("subtotal", 0) or 0)
            unit_price = float(item.get("unit_price", 0) or 0)
            values = [
                stt,
                inv.get("created_at", ""),
                inv.get("invoice_number", ""),
                inv.get("customer_name", "Khách lẻ") or "Khách lẻ",
                item.get("product_name", ""),
                qty,
                item.get("sale_unit", "") or "",
                unit_price,
                subtotal,
                inv.get("payment_method", ""),
            ]
            for col, value in enumerate(values, 1):
                cell = ws.cell(row, col, value)
                cell.border = border
                cell.alignment = Alignment(vertical="center")
                if col in (8, 9):
                    cell.number_format = '#,##0 "đ"'
                if col in (1, 6, 7):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
            total_qty += qty
            total_amount += subtotal
            stt += 1
            row += 1

    row += 1
    summary = [
        ("Tổng số hóa đơn", len(invoice_numbers)),
        ("Tổng số dòng sản phẩm", stt - 1),
        ("Tổng số lượng bán", total_qty),
        ("Tổng doanh thu", total_amount),
    ]
    for label, value in summary:
        ws.cell(row, 1, label).font = Font(bold=True)
        ws.cell(row, 2, value).font = Font(bold=True)
        if "doanh thu" in label.lower():
            ws.cell(row, 2).number_format = '#,##0 "đ"'
        row += 1

    for column_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 45)

    ws.freeze_panes = "A5"
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


def return_summary(invoice_id: int):
    return get_sale_return_summary(invoice_id)

def return_history(invoice_id: int):
    return get_sale_returns(invoice_id)

def process_return(invoice_id: int, items, refund_method: str, note: str, created_by: str = ""):
    from services.auth_service import has_permission, current_user
    from services.hkd_accounting_service import (
        assert_accounting_date_open,
        sale_book_date,
    )
    if not has_permission("return_invoice"):
        raise PermissionError("Chỉ Admin mới được trả hàng/hoàn tiền.")
    invoice_date = sale_book_date(invoice_id)
    assert_accounting_date_open(
        invoice_date,
        "trả hàng hoặc hoàn tiền cho hóa đơn",
    )
    created_by = created_by or current_user().username
    result = create_sale_return(invoice_id, items, refund_method, note, created_by)
    try:
        from database import get_connection
        from services.customer_service import (
            reverse_points_for_return,
            sync_all_customers,
        )
        conn = get_connection()
        try:
            sale = conn.execute(
                "SELECT customer_id FROM sales WHERE id=?",
                (int(invoice_id),),
            ).fetchone()
        finally:
            conn.close()
        customer_id = int(sale["customer_id"] or 0) if sale else 0
        if customer_id:
            return_number, refund_amount = result
            reverse_points_for_return(
                customer_id,
                refund_amount,
                return_number,
                created_by,
            )
            sync_all_customers()
    except Exception:
        pass
    from services.activity_service import log_activity
    log_activity("Trả hàng / hoàn tiền", f"Hóa đơn #{invoice_id} - {refund_method}. {note}", "return", "sale", invoice_id, after={"items": items, "refund_method": refund_method})
    return result
