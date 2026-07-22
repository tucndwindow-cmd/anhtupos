from __future__ import annotations

from pathlib import Path
from database import get_products, get_sales, get_sale_items, get_connection


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


def _sales_between(start_date: str = "", end_date: str = ""):
    return get_sales(999999, start_date or None, end_date or None)


def products_report_rows():
    rows = []
    for p in get_products(limit=999999):
        stock = float(p.get("stock", 0) or 0)
        cost = float(p.get("cost_price", 0) or 0)
        rows.append({
            "Tên sản phẩm": p.get("name", ""),
            "SKU": p.get("sku", ""),
            "Danh mục": p.get("category", ""),
            "Giá vốn": cost,
            "Giá bán": float(p.get("selling_price", 0) or 0),
            "Tồn kho": stock,
            "Đơn vị": p.get("unit", ""),
            "Giá trị tồn": stock * cost,
            "Trạng thái": "Đang bán" if int(p.get("is_active", 1) or 1) == 1 else "Ngừng bán",
        })
    return rows


def sales_detail_rows(start_date: str = "", end_date: str = ""):
    invoices = _sales_between(start_date, end_date)
    rows = []
    stt = 1
    invoice_numbers = set()
    total_qty = 0.0
    total_amount = 0.0
    total_profit = 0.0

    for inv in invoices:
        invoice_numbers.add(inv.get("invoice_number", ""))
        total_profit += float(inv.get("profit", 0) or 0)
        for item in get_sale_items(inv["id"]):
            qty = float(item.get("quantity", 0) or 0)
            subtotal = float(item.get("subtotal", 0) or 0)
            rows.append({
                "STT": stt,
                "Thời gian bán": inv.get("created_at", ""),
                "Mã hóa đơn": inv.get("invoice_number", ""),
                "Khách hàng": inv.get("customer_name", "") or "Khách lẻ",
                "Tên sản phẩm": item.get("product_name", ""),
                "Số lượng": qty,
                "Đơn vị": item.get("sale_unit", "") or "",
                "Đơn giá": float(item.get("unit_price", 0) or 0),
                "Thành tiền": subtotal,
                "Thanh toán": inv.get("payment_method", ""),
            })
            stt += 1
            total_qty += qty
            total_amount += subtotal

    summary = {
        "Tổng số hóa đơn": len(invoice_numbers),
        "Tổng dòng sản phẩm": len(rows),
        "Tổng số lượng": total_qty,
        "Tổng doanh thu": total_amount,
        "Tổng lợi nhuận": total_profit,
    }
    return rows, summary


def revenue_report_rows(start_date: str = "", end_date: str = ""):
    invoices = _sales_between(start_date, end_date)
    grouped = {}
    for inv in invoices:
        day = str(inv.get("created_at", ""))[:10]
        if day not in grouped:
            grouped[day] = {"Ngày": day, "Số hóa đơn": 0, "Doanh thu": 0.0, "Giá vốn": 0.0, "Lợi nhuận": 0.0}
        grouped[day]["Số hóa đơn"] += 1
        grouped[day]["Doanh thu"] += float(inv.get("total_amount", 0) or 0)
        grouped[day]["Giá vốn"] += float(inv.get("total_cost", 0) or 0)
        grouped[day]["Lợi nhuận"] += float(inv.get("profit", 0) or 0)
    return [grouped[k] for k in sorted(grouped.keys(), reverse=True)]


def best_selling_rows(start_date: str = "", end_date: str = "", limit: int = 100):
    invoices = _sales_between(start_date, end_date)
    grouped = {}
    for inv in invoices:
        for item in get_sale_items(inv["id"]):
            pid = item.get("product_id") or item.get("product_name")
            if pid not in grouped:
                grouped[pid] = {
                    "Tên sản phẩm": item.get("product_name", ""),
                    "SKU": item.get("sku", ""),
                    "Số lượng bán": 0.0,
                    "Doanh thu": 0.0,
                    "Giá vốn": 0.0,
                    "Lợi nhuận": 0.0,
                    "Số hóa đơn": set(),
                }
            qty = float(item.get("quantity", 0) or 0)
            amount = float(item.get("subtotal", 0) or 0)
            cost = float(item.get("cost_price", 0) or 0) * qty
            grouped[pid]["Số lượng bán"] += qty
            grouped[pid]["Doanh thu"] += amount
            grouped[pid]["Giá vốn"] += cost
            grouped[pid]["Lợi nhuận"] += amount - cost
            grouped[pid]["Số hóa đơn"].add(inv.get("invoice_number", ""))

    rows = []
    for item in grouped.values():
        invoice_count = len(item["Số hóa đơn"])
        del item["Số hóa đơn"]
        item["Số hóa đơn"] = invoice_count
        rows.append(item)
    rows.sort(key=lambda x: (float(x.get("Doanh thu", 0) or 0), float(x.get("Số lượng bán", 0) or 0)), reverse=True)
    return rows[:limit]


def low_stock_rows():
    rows = []
    for p in get_products(limit=999999):
        stock = float(p.get("stock", 0) or 0)
        min_stock = float(p.get("min_stock", 0) or 0)
        if stock <= min_stock:
            rows.append({
                "Tên sản phẩm": p.get("name", ""),
                "SKU": p.get("sku", ""),
                "Danh mục": p.get("category", ""),
                "Tồn kho": stock,
                "Tồn tối thiểu": min_stock,
                "Thiếu so với mức tối thiểu": max(0, min_stock - stock),
                "Đơn vị": p.get("unit", ""),
                "Giá vốn": float(p.get("cost_price", 0) or 0),
                "Giá trị tồn": stock * float(p.get("cost_price", 0) or 0),
            })
    rows.sort(key=lambda x: (float(x.get("Tồn kho", 0) or 0), -float(x.get("Thiếu so với mức tối thiểu", 0) or 0)))
    return rows


def slow_moving_rows(start_date: str = "", end_date: str = ""):
    sold = {}
    invoices = _sales_between(start_date, end_date)
    for inv in invoices:
        for item in get_sale_items(inv["id"]):
            pid = item.get("product_id")
            sold[pid] = sold.get(pid, 0) + float(item.get("quantity", 0) or 0)

    rows = []
    for p in get_products(limit=999999):
        pid = p.get("id")
        stock = float(p.get("stock", 0) or 0)
        qty_sold = float(sold.get(pid, 0) or 0)
        if stock > 0 and qty_sold <= 0:
            rows.append({
                "Tên sản phẩm": p.get("name", ""),
                "SKU": p.get("sku", ""),
                "Danh mục": p.get("category", ""),
                "Tồn kho": stock,
                "Đã bán trong kỳ": qty_sold,
                "Giá vốn": float(p.get("cost_price", 0) or 0),
                "Giá trị tồn": stock * float(p.get("cost_price", 0) or 0),
                "Gợi ý": "Tồn còn hàng nhưng chưa bán trong kỳ",
            })
    rows.sort(key=lambda x: float(x.get("Giá trị tồn", 0) or 0), reverse=True)
    return rows


def customer_sales_rows(start_date: str = "", end_date: str = ""):
    invoices = _sales_between(start_date, end_date)
    grouped = {}
    for inv in invoices:
        name = inv.get("customer_name") or "Khách lẻ"
        if name not in grouped:
            grouped[name] = {"Khách hàng": name, "Số hóa đơn": 0, "Doanh thu": 0.0, "Lợi nhuận": 0.0}
        grouped[name]["Số hóa đơn"] += 1
        grouped[name]["Doanh thu"] += float(inv.get("total_amount", 0) or 0)
        grouped[name]["Lợi nhuận"] += float(inv.get("profit", 0) or 0)
    rows = list(grouped.values())
    rows.sort(key=lambda x: float(x.get("Doanh thu", 0) or 0), reverse=True)
    return rows


def payment_method_rows(start_date: str = "", end_date: str = ""):
    invoices = _sales_between(start_date, end_date)
    labels = {"cash": "Tiền mặt", "bank": "Chuyển khoản", "card": "Thẻ", "debt": "Ghi nợ"}
    grouped = {}
    for inv in invoices:
        method = inv.get("payment_method") or "cash"
        label = labels.get(method, method)
        if label not in grouped:
            grouped[label] = {"Hình thức thanh toán": label, "Số hóa đơn": 0, "Doanh thu": 0.0, "Lợi nhuận": 0.0}
        grouped[label]["Số hóa đơn"] += 1
        grouped[label]["Doanh thu"] += float(inv.get("total_amount", 0) or 0)
        grouped[label]["Lợi nhuận"] += float(inv.get("profit", 0) or 0)
    return list(grouped.values())


def report_summary(rows):
    return {
        "Tổng dòng": len(rows),
        "Tổng số lượng": sum(float(r.get("Số lượng", r.get("Số lượng bán", r.get("Tồn kho", 0))) or 0) for r in rows),
        "Tổng doanh thu": sum(float(r.get("Doanh thu", 0) or 0) for r in rows),
        "Tổng lợi nhuận": sum(float(r.get("Lợi nhuận", 0) or 0) for r in rows),
        "Tổng giá trị tồn": sum(float(r.get("Giá trị tồn", 0) or 0) for r in rows),
    }


def _style_workbook(ws, title: str, subtitle: str = ""):
    from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
    from openpyxl.utils import get_column_letter

    max_col = max(ws.max_column, 1)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    title_cell = ws.cell(1, 1)
    title_cell.value = title
    title_cell.font = Font(size=16, bold=True, color="FFFFFF")
    title_cell.fill = PatternFill(fill_type="solid", fgColor="1E40AF")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    if subtitle:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
        sub = ws.cell(2, 1)
        sub.value = subtitle
        sub.font = Font(italic=True, color="64748B")
        sub.alignment = Alignment(horizontal="left")

    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill(fill_type="solid", fgColor="DBEAFE")
    header_font = Font(bold=True, color="0F172A")

    for cell in ws[4]:
        cell.font = header_font
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center")

    money_headers = {
        "Giá vốn", "Giá bán", "Giá trị tồn", "Đơn giá", "Thành tiền",
        "Doanh thu", "Lợi nhuận", "Tổng doanh thu", "Tổng lợi nhuận"
    }
    header_map = {ws.cell(4, c).value: c for c in range(1, ws.max_column + 1)}

    for row in ws.iter_rows(min_row=5, max_row=ws.max_row):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(vertical="center")

    for header, col in header_map.items():
        if header in money_headers:
            for row in range(5, ws.max_row + 1):
                ws.cell(row, col).number_format = '#,##0 "đ"'
        if header in {"STT", "Số lượng", "Số lượng bán", "Đơn vị", "Số hóa đơn", "Tồn kho", "Tồn tối thiểu"}:
            for row in range(5, ws.max_row + 1):
                ws.cell(row, col).alignment = Alignment(horizontal="center", vertical="center")

    for column_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 50)

    ws.freeze_panes = "A5"


def export_rows_excel(rows, output_path: str, title: str, subtitle: str = "", summary: dict | None = None):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "Bao cao"

    if not rows:
        rows = [{"Thông báo": "Không có dữ liệu"}]

    headers = list(rows[0].keys())
    for col, header in enumerate(headers, 1):
        ws.cell(4, col, header)

    for r, item in enumerate(rows, 5):
        for c, header in enumerate(headers, 1):
            ws.cell(r, c, item.get(header, ""))

    if summary:
        row = ws.max_row + 2
        ws.cell(row, 1, "TỔNG KẾT").font = Font(bold=True, size=13)
        for label, value in summary.items():
            row += 1
            ws.cell(row, 1, label).font = Font(bold=True)
            ws.cell(row, 2, value).font = Font(bold=True)
            if isinstance(value, (int, float)) and any(k in label.lower() for k in ["doanh thu", "lợi nhuận", "tồn"]):
                ws.cell(row, 2).number_format = '#,##0 "đ"'

    _style_workbook(ws, title, subtitle)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


def _query_rows(sql: str, params=()):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def staff_sales_rows(start_date: str = "", end_date: str = ""):
    """Doanh thu theo nhân viên/ca bán; tương thích DB cũ chưa lưu người bán trên sales."""
    start = (start_date or "0000-01-01") + " 00:00:00"
    end = (end_date or "9999-12-31") + " 23:59:59"
    rows = _query_rows("""
        SELECT COALESCE(NULLIF(s.cashier_username,''), 'Chưa xác định') AS staff,
               COUNT(DISTINCT s.id) AS invoice_count,
               COALESCE(SUM(s.total_amount),0) AS revenue,
               COALESCE(SUM(s.total_cost),0) AS cost,
               COALESCE(SUM(s.profit),0) AS profit
        FROM sales s
        WHERE s.created_at BETWEEN ? AND ? AND COALESCE(s.status,'completed') != 'cancelled'
        GROUP BY COALESCE(NULLIF(s.cashier_username,''), 'Chưa xác định')
        ORDER BY revenue DESC
    """, (start, end))
    return [{"Nhân viên": r["staff"], "Số hóa đơn": r["invoice_count"],
             "Doanh thu": r["revenue"], "Giá vốn": r["cost"], "Lợi nhuận": r["profit"]} for r in rows]


def debt_overview_rows():
    rows = _query_rows("""
        SELECT 'Khách hàng' kind, COALESCE(NULLIF(d.customer_name,''),'Không tên') name,
               COALESCE(SUM(d.remaining_amount),0) debt
        FROM customer_debts d
        WHERE COALESCE(d.remaining_amount,0) > 0
        GROUP BY d.customer_id, d.customer_name
        UNION ALL
        SELECT 'Nhà cung cấp', COALESCE(NULLIF(d.supplier_name,''),'Không tên'),
               COALESCE(SUM(d.remaining_amount),0)
        FROM supplier_debts d
        WHERE COALESCE(d.remaining_amount,0) > 0
        GROUP BY d.supplier_id, d.supplier_name
        ORDER BY debt DESC
    """)
    return [{"Đối tượng": r["kind"], "Tên": r["name"], "Công nợ còn lại": r["debt"]} for r in rows]


def cashflow_rows(start_date: str = "", end_date: str = ""):
    start = (start_date or "0000-01-01") + " 00:00:00"
    end = (end_date or "9999-12-31") + " 23:59:59"
    rows = _query_rows("""
        SELECT substr(created_at,1,10) day,
               COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END),0) income,
               COALESCE(SUM(CASE WHEN transaction_type='expense' THEN amount ELSE 0 END),0) expense
        FROM cashbook_transactions
        WHERE created_at BETWEEN ? AND ? AND COALESCE(status,'active')='active'
        GROUP BY substr(created_at,1,10) ORDER BY day DESC
    """, (start, end))
    return [{"Ngày": r["day"], "Tổng thu": r["income"], "Tổng chi": r["expense"],
             "Dòng tiền ròng": float(r["income"] or 0)-float(r["expense"] or 0)} for r in rows]


def returns_report_rows(start_date: str = "", end_date: str = ""):
    start = (start_date or "0000-01-01") + " 00:00:00"
    end = (end_date or "9999-12-31") + " 23:59:59"
    rows = _query_rows("""
        SELECT r.return_number, r.invoice_number,
               r.refund_amount, r.refund_method, r.note, r.created_by, r.created_at
        FROM sales_returns r
        WHERE r.created_at BETWEEN ? AND ? ORDER BY r.created_at DESC
    """, (start, end))
    labels = {"cash":"Tiền mặt", "bank":"Chuyển khoản", "none":"Không hoàn tiền"}
    return [{"Mã trả hàng": r["return_number"], "Hóa đơn gốc": r["invoice_number"],
             "Tiền hoàn": r["refund_amount"], "Hình thức hoàn": labels.get(r["refund_method"], r["refund_method"]),
             "Lý do": r["note"], "Người thực hiện": r["created_by"], "Thời gian": r["created_at"]} for r in rows]


def _date_bounds(start_date: str = "", end_date: str = "") -> tuple[str, str]:
    start = (start_date or "0000-01-01") + " 00:00:00"
    end = (end_date or "9999-12-31") + " 23:59:59"
    return start, end


def profit_by_product_rows(start_date: str = "", end_date: str = ""):
    start, end = _date_bounds(start_date, end_date)
    return _query_rows(
        """
        SELECT
            COALESCE(si.product_name,'Sản phẩm') AS "Tên sản phẩm",
            COALESCE(si.sku,'') AS "SKU",
            COALESCE(SUM(si.quantity),0) AS "Số lượng bán",
            COALESCE(SUM(si.subtotal),0) AS "Doanh thu",
            COALESCE(SUM(si.quantity * si.cost_price),0) AS "Giá vốn",
            COALESCE(SUM(si.subtotal - si.quantity * si.cost_price),0) AS "Lợi nhuận",
            CASE
                WHEN COALESCE(SUM(si.subtotal),0)=0 THEN 0
                ELSE COALESCE(SUM(si.subtotal - si.quantity * si.cost_price),0)
                     * 100.0 / SUM(si.subtotal)
            END AS "Biên lợi nhuận (%)"
        FROM sale_items si
        JOIN sales s ON s.id=si.sale_id
        WHERE s.created_at BETWEEN ? AND ?
          AND lower(COALESCE(s.status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY si.product_id, si.product_name, si.sku
        ORDER BY "Lợi nhuận" DESC, "Doanh thu" DESC
        """,
        (start, end),
    )


def profit_by_category_rows(start_date: str = "", end_date: str = ""):
    start, end = _date_bounds(start_date, end_date)
    return _query_rows(
        """
        SELECT
            COALESCE(NULLIF(p.category,''),'Khác') AS "Danh mục",
            COUNT(DISTINCT s.id) AS "Số hóa đơn",
            COALESCE(SUM(si.quantity),0) AS "Số lượng bán",
            COALESCE(SUM(si.subtotal),0) AS "Doanh thu",
            COALESCE(SUM(si.quantity * si.cost_price),0) AS "Giá vốn",
            COALESCE(SUM(si.subtotal - si.quantity * si.cost_price),0) AS "Lợi nhuận",
            CASE
                WHEN COALESCE(SUM(si.subtotal),0)=0 THEN 0
                ELSE COALESCE(SUM(si.subtotal - si.quantity * si.cost_price),0)
                     * 100.0 / SUM(si.subtotal)
            END AS "Biên lợi nhuận (%)"
        FROM sale_items si
        JOIN sales s ON s.id=si.sale_id
        LEFT JOIN products p ON p.id=si.product_id
        WHERE s.created_at BETWEEN ? AND ?
          AND lower(COALESCE(s.status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY COALESCE(NULLIF(p.category,''),'Khác')
        ORDER BY "Lợi nhuận" DESC, "Doanh thu" DESC
        """,
        (start, end),
    )


def hourly_sales_rows(start_date: str = "", end_date: str = ""):
    start, end = _date_bounds(start_date, end_date)
    return _query_rows(
        """
        SELECT
            substr(created_at,12,2) || ':00 - ' ||
            printf('%02d', (CAST(substr(created_at,12,2) AS INTEGER)+1) % 24)
            || ':00' AS "Khung giờ",
            COUNT(*) AS "Số hóa đơn",
            COALESCE(SUM(total_amount),0) AS "Doanh thu",
            COALESCE(SUM(profit),0) AS "Lợi nhuận",
            CASE WHEN COUNT(*)=0 THEN 0
                 ELSE COALESCE(SUM(total_amount),0) * 1.0 / COUNT(*)
            END AS "Giá trị đơn TB"
        FROM sales
        WHERE created_at BETWEEN ? AND ?
          AND lower(COALESCE(status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY substr(created_at,12,2)
        ORDER BY substr(created_at,12,2)
        """,
        (start, end),
    )


def monthly_sales_rows(start_date: str = "", end_date: str = ""):
    start, end = _date_bounds(start_date, end_date)
    return _query_rows(
        """
        SELECT
            substr(created_at,1,7) AS "Tháng",
            COUNT(*) AS "Số hóa đơn",
            COALESCE(SUM(total_amount),0) AS "Doanh thu",
            COALESCE(SUM(total_cost),0) AS "Giá vốn",
            COALESCE(SUM(profit),0) AS "Lợi nhuận",
            CASE WHEN COUNT(*)=0 THEN 0
                 ELSE COALESCE(SUM(total_amount),0) * 1.0 / COUNT(*)
            END AS "Giá trị đơn TB"
        FROM sales
        WHERE created_at BETWEEN ? AND ?
          AND lower(COALESCE(status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY substr(created_at,1,7)
        ORDER BY substr(created_at,1,7)
        """,
        (start, end),
    )


def inventory_value_by_category_rows():
    return _query_rows(
        """
        SELECT
            COALESCE(NULLIF(category,''),'Khác') AS "Danh mục",
            COUNT(*) AS "Số sản phẩm",
            COALESCE(SUM(stock),0) AS "Tổng tồn",
            COALESCE(SUM(stock * cost_price),0) AS "Giá trị tồn",
            COALESCE(SUM(CASE WHEN stock <= min_stock THEN 1 ELSE 0 END),0)
                AS "Sắp hết"
        FROM products
        WHERE COALESCE(is_active,1)=1
        GROUP BY COALESCE(NULLIF(category,''),'Khác')
        ORDER BY "Giá trị tồn" DESC
        """
    )


def management_snapshot(start_date: str = "", end_date: str = "") -> dict:
    revenue_rows = revenue_report_rows(start_date, end_date)
    product_rows = profit_by_product_rows(start_date, end_date)
    category_rows = profit_by_category_rows(start_date, end_date)
    total_revenue = sum(float(r.get("Doanh thu", 0) or 0) for r in revenue_rows)
    total_profit = sum(float(r.get("Lợi nhuận", 0) or 0) for r in revenue_rows)
    total_orders = sum(float(r.get("Số hóa đơn", 0) or 0) for r in revenue_rows)
    return {
        "orders": total_orders,
        "revenue": total_revenue,
        "profit": total_profit,
        "margin": total_profit * 100.0 / total_revenue if total_revenue else 0.0,
        "products": len(product_rows),
        "categories": len(category_rows),
    }
