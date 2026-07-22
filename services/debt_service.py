from database import get_connection, get_vietnam_time


def _now():
    return get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")


def list_debts(kind="customer", search="", open_only=False):
    table = "customer_debts" if kind == "customer" else "supplier_debts"
    name_col = "customer_name" if kind == "customer" else "supplier_name"
    ref_col = "invoice_number" if kind == "customer" else "purchase_number"
    conn = get_connection()
    try:
        kw = f"%{search.strip()}%"
        sql = f"""SELECT *, {name_col} AS party_name, {ref_col} AS reference_no
                  FROM {table}
                  WHERE ({name_col} LIKE ? OR COALESCE({ref_col},'') LIKE ?)"""
        params = [kw, kw]
        if open_only:
            sql += " AND remaining_amount > 0.0001"
        sql += " ORDER BY id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def debt_summary(kind="customer"):
    table = "customer_debts" if kind == "customer" else "supplier_debts"
    conn = get_connection()
    try:
        row = conn.execute(
            f"""SELECT COUNT(*), COALESCE(SUM(total_amount),0),
                       COALESCE(SUM(paid_amount),0), COALESCE(SUM(remaining_amount),0)
                FROM {table}"""
        ).fetchone()
        return {"count": row[0] or 0, "total": row[1] or 0,
                "paid": row[2] or 0, "remaining": row[3] or 0}
    finally:
        conn.close()


def create_debt(kind, party_id, party_name, reference_no, total_amount, paid_amount=0, note=""):
    total = float(total_amount or 0)
    paid = float(paid_amount or 0)
    if total <= 0:
        raise ValueError("Số tiền công nợ phải lớn hơn 0.")
    if paid < 0 or paid > total:
        raise ValueError("Số tiền đã trả không hợp lệ.")
    table = "customer_debts" if kind == "customer" else "supplier_debts"
    id_col = "customer_id" if kind == "customer" else "supplier_id"
    name_col = "customer_name" if kind == "customer" else "supplier_name"
    ref_col = "invoice_number" if kind == "customer" else "purchase_number"
    conn = get_connection()
    try:
        conn.execute(
            f"""INSERT INTO {table}({id_col},{name_col},{ref_col},total_amount,paid_amount,remaining_amount,note,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",
            (party_id, party_name.strip(), reference_no.strip(), total, paid, total-paid, note.strip(), _now())
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def record_payment(kind, debt_id, amount, payment_method="cash", note=""):
    from services.auth_service import has_permission, current_user
    permission = "collect_customer_debt" if kind == "customer" else "pay_supplier_debt"
    if not has_permission(permission): raise PermissionError("Tài khoản không có quyền thực hiện thanh toán công nợ này.")
    table = "customer_debts" if kind == "customer" else "supplier_debts"
    pay_table = "customer_debt_payments" if kind == "customer" else "supplier_debt_payments"
    id_col = "customer_id" if kind == "customer" else "supplier_id"
    amount = float(amount or 0)
    if amount <= 0:
        raise ValueError("Số tiền thanh toán phải lớn hơn 0.")
    conn = get_connection()
    try:
        row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (debt_id,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy khoản công nợ.")
        remaining = float(row["remaining_amount"] or 0)
        if amount > remaining + 0.0001:
            raise ValueError("Số tiền thanh toán lớn hơn số nợ còn lại.")
        new_paid = float(row["paid_amount"] or 0) + amount
        new_remaining = max(0, float(row["total_amount"] or 0) - new_paid)
        conn.execute(f"UPDATE {table} SET paid_amount=?, remaining_amount=? WHERE id=?",
                     (new_paid, new_remaining, debt_id))
        conn.execute(
            f"""INSERT INTO {pay_table}(debt_id,{id_col},amount,payment_method,note,created_at)
                VALUES(?,?,?,?,?,?)""",
            (debt_id, row[id_col], amount, payment_method, note.strip(), _now())
        )
        # Module 74: ghi sổ quỹ trong cùng transaction để công nợ và tiền luôn khớp.
        try:
            from services.cashbook_service import create_transaction
            party_name_col = "customer_name" if kind == "customer" else "supplier_name"
            ref_col = "invoice_number" if kind == "customer" else "purchase_number"
            create_transaction(
                "receipt" if kind == "customer" else "payment", amount,
                "Thu nợ khách hàng" if kind == "customer" else "Trả nợ nhà cung cấp",
                f"Thanh toán công nợ - {row[party_name_col]}", payment_method,
                "customer_debt" if kind == "customer" else "supplier_debt", debt_id,
                row[ref_col] or "", note, conn=conn,
            )
        except Exception:
            raise
        conn.commit()
        from services.activity_service import log_activity
        log_activity("Thanh toán công nợ", f"{kind} #{debt_id}: {amount:,.0f} đ - {payment_method}", "debt", kind + "_debt", debt_id, before={"remaining": remaining}, after={"remaining": new_remaining})
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def payment_history(kind, debt_id):
    table = "customer_debt_payments" if kind == "customer" else "supplier_debt_payments"
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(
            f"SELECT * FROM {table} WHERE debt_id=? ORDER BY id DESC", (debt_id,)
        ).fetchall()]
    finally:
        conn.close()


def customer_debt_detail_report(customer_id, date_from, date_to):
    """Tạo dữ liệu sổ chi tiết công nợ khách hàng theo khoảng ngày.

    Ghi nợ là phần thực tế chuyển thành công nợ tại thời điểm bán
    (tổng hóa đơn trừ khoản đã thanh toán ban đầu). Các lần thu nợ là ghi có.
    """
    customer_id = int(customer_id)
    start = str(date_from)[:10]
    end = str(date_to)[:10]
    start_dt = start + " 00:00:00"
    end_dt = end + " 23:59:59"
    conn = get_connection()
    try:
        customer = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if not customer:
            raise ValueError("Không tìm thấy khách hàng.")

        # paid_amount gồm khoản trả ban đầu và các lần thu nợ. Tách khoản trả ban đầu
        # bằng tổng payment history để không ghi nhận trùng.
        debts = conn.execute(
            """SELECT d.*,
                      COALESCE((SELECT SUM(p.amount) FROM customer_debt_payments p
                                WHERE p.debt_id=d.id),0) AS history_paid
               FROM customer_debts d
               WHERE d.customer_id=?
               ORDER BY d.created_at, d.id""",
            (customer_id,),
        ).fetchall()

        opening = 0.0
        events = []
        period_debit = 0.0
        period_credit = 0.0

        for debt in debts:
            debt = dict(debt)
            created = str(debt.get("created_at") or "")
            total = float(debt.get("total_amount") or 0)
            history_paid = float(debt.get("history_paid") or 0)
            initial_paid = max(0.0, float(debt.get("paid_amount") or 0) - history_paid)
            debt_increase = max(0.0, total - initial_paid)

            if created < start_dt:
                opening += debt_increase
            elif created <= end_dt:
                invoice_no = str(debt.get("invoice_number") or "")
                sale = conn.execute(
                    "SELECT * FROM sales WHERE invoice_number=? ORDER BY id DESC LIMIT 1",
                    (invoice_no,),
                ).fetchone() if invoice_no else None
                items = []
                if sale:
                    items = [dict(r) for r in conn.execute(
                        """SELECT sku, product_name, sale_unit, quantity, unit_price, subtotal
                           FROM sale_items WHERE sale_id=? ORDER BY id""",
                        (sale["id"],),
                    ).fetchall()]
                events.append({
                    "timestamp": created,
                    "type": "debt",
                    "reference": invoice_no or f"CN{debt['id']:06d}",
                    "description": "Bán hàng" if sale else (debt.get("note") or "Ghi nhận công nợ"),
                    "debit": debt_increase,
                    "credit": 0.0,
                    "items": items,
                    "debt_id": debt["id"],
                })
                period_debit += debt_increase

            payments = conn.execute(
                """SELECT * FROM customer_debt_payments
                   WHERE debt_id=? ORDER BY created_at, id""",
                (debt["id"],),
            ).fetchall()
            for payment in payments:
                payment = dict(payment)
                paid_at = str(payment.get("created_at") or "")
                amount = float(payment.get("amount") or 0)
                if paid_at < start_dt:
                    opening -= amount
                elif paid_at <= end_dt:
                    events.append({
                        "timestamp": paid_at,
                        "type": "payment",
                        "reference": f"TT{int(payment['id']):06d}",
                        "description": "Thanh toán" + (f" - {payment.get('note')}" if payment.get("note") else ""),
                        "debit": 0.0,
                        "credit": amount,
                        "items": [],
                        "debt_id": debt["id"],
                        "payment_method": payment.get("payment_method") or "cash",
                    })
                    period_credit += amount

        events.sort(key=lambda x: (x["timestamp"], 0 if x["type"] == "debt" else 1, x["reference"]))
        closing = opening + period_debit - period_credit
        settings = conn.execute("SELECT * FROM settings WHERE id=1").fetchone()
        return {
            "customer": dict(customer),
            "settings": dict(settings) if settings else {},
            "date_from": start,
            "date_to": end,
            "opening": opening,
            "period_debit": period_debit,
            "period_credit": period_credit,
            "closing": closing,
            "events": events,
        }
    finally:
        conn.close()


def export_customer_debt_detail_xlsx(customer_id, date_from, date_to, output_path):
    """Xuất sổ chi tiết công nợ gần giống mẫu KiotViet người dùng cung cấp."""
    from datetime import datetime
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.page import PageMargins

    report = customer_debt_detail_report(customer_id, date_from, date_to)
    customer = report["customer"]
    settings = report["settings"]

    wb = Workbook()
    ws = wb.active
    ws.title = "Công nợ chi tiết"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A12"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins = PageMargins(left=0.25, right=0.25, top=0.35, bottom=0.35, header=0.15, footer=0.15)
    ws.print_title_rows = "11:11"

    widths = [14, 16, 42, 10, 12, 16, 17, 17, 17]
    for idx, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    thin = Side(style="thin", color="B7C9DD")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    blue = "1D4ED8"
    light_blue = "DBEAFE"
    pale = "EFF6FF"
    dark = "0F172A"
    number_fmt = '#,##0;[Red]-#,##0;"-"'

    ws["A1"] = str(settings.get("store_name") or "AN TU POS").upper()
    ws["A1"].font = Font(size=15, bold=True, color=blue)
    ws["A2"], ws["B2"] = "Chi nhánh:", str(settings.get("store_name") or "Cửa hàng trung tâm")
    ws["A3"], ws["B3"] = "Địa chỉ:", str(settings.get("address") or "")
    ws["A4"], ws["B4"] = "Điện thoại:", str(settings.get("phone") or "")
    for r in range(2, 5):
        ws[f"A{r}"].font = Font(bold=True, color=dark)
    ws.merge_cells("B2:I2"); ws.merge_cells("B3:I3"); ws.merge_cells("B4:I4")

    ws.merge_cells("A5:I5")
    ws["A5"] = ("CÔNG NỢ CHI TIẾT KHÁCH HÀNG\n"
                 f"Từ ngày {datetime.strptime(report['date_from'], '%Y-%m-%d').strftime('%d/%m/%Y')} "
                 f"đến ngày {datetime.strptime(report['date_to'], '%Y-%m-%d').strftime('%d/%m/%Y')}")
    ws["A5"].font = Font(size=15, bold=True, color=dark)
    ws["A5"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[5].height = 40

    ws["A7"], ws["B7"] = "Khách hàng:", str(customer.get("name") or "")
    ws["A8"], ws["B8"] = "Mã KH:", f"KH{int(customer['id']):06d}"
    ws["A9"], ws["B9"] = "Điện thoại:", str(customer.get("phone") or "")
    ws.merge_cells("B7:D7"); ws.merge_cells("B8:D8"); ws.merge_cells("B9:D9")
    for r in range(7, 10):
        ws[f"A{r}"].font = Font(bold=True)
        ws[f"B{r}"].font = Font(bold=(r == 7))

    ws["F7"], ws["H7"] = "Nợ đầu kỳ:", report["opening"]
    ws["F8"], ws["H8"], ws["I8"] = "Phát sinh trong kỳ:", report["period_debit"], report["period_credit"]
    ws["F9"], ws["H9"] = "Nợ cuối kỳ:", report["closing"]
    for cell in ("F7", "F8", "F9"):
        ws[cell].font = Font(bold=True)
    for cell in ("H7", "H8", "I8", "H9"):
        ws[cell].number_format = number_fmt
        ws[cell].font = Font(bold=True, color=("B91C1C" if cell == "H9" and report["closing"] > 0 else dark))
        ws[cell].alignment = Alignment(horizontal="right")
    ws["H8"].fill = PatternFill("solid", fgColor="FEE2E2")
    ws["I8"].fill = PatternFill("solid", fgColor="DCFCE7")

    headers = ["Thời gian", "Mã", "Diễn giải", "ĐVT", "Số lượng", "Giá bán/trả", "Thành tiền", "Ghi nợ", "Ghi có"]
    for c, text in enumerate(headers, 1):
        cell = ws.cell(11, c, text)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=blue)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[11].height = 32

    row = 12
    running = float(report["opening"])
    for event in report["events"]:
        dt = datetime.strptime(event["timestamp"][:19], "%Y-%m-%d %H:%M:%S") if event["timestamp"] else None
        running += float(event["debit"]) - float(event["credit"])
        vals = [dt, event["reference"], event["description"], "", "", "", "", event["debit"] or None, event["credit"] or None]
        for c, value in enumerate(vals, 1):
            cell = ws.cell(row, c, value)
            cell.border = border
            cell.fill = PatternFill("solid", fgColor=pale if event["type"] == "debt" else "F0FDF4")
            cell.font = Font(bold=True, color=dark)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.cell(row, 1).number_format = "dd/mm/yyyy\nhh:mm"
        for c in range(5, 10): ws.cell(row, c).number_format = number_fmt
        ws.row_dimensions[row].height = 34
        row += 1

        for item in event.get("items") or []:
            item_vals = ["", item.get("sku") or "", item.get("product_name") or "", item.get("sale_unit") or "",
                         item.get("quantity") or 0, item.get("unit_price") or 0, item.get("subtotal") or 0, "", ""]
            for c, value in enumerate(item_vals, 1):
                cell = ws.cell(row, c, value)
                cell.border = border
                cell.alignment = Alignment(vertical="center", wrap_text=(c == 3), horizontal="right" if c in (5,6,7) else "left")
                if c in (5,6,7): cell.number_format = number_fmt
                if c in (1,8,9): cell.fill = PatternFill("solid", fgColor="F8FAFC")
            ws.row_dimensions[row].height = 32
            row += 1

    if not report["events"]:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=9)
        ws.cell(row, 1, "Không có phát sinh công nợ trong khoảng thời gian đã chọn.")
        ws.cell(row, 1).alignment = Alignment(horizontal="center")
        ws.cell(row, 1).font = Font(italic=True, color="64748B")
        row += 1

    total_row = row
    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=7)
    ws.cell(total_row, 1, "TỔNG PHÁT SINH TRONG KỲ")
    ws.cell(total_row, 8, report["period_debit"])
    ws.cell(total_row, 9, report["period_credit"])
    for c in range(1, 10):
        cell = ws.cell(total_row, c)
        cell.border = border; cell.fill = PatternFill("solid", fgColor=light_blue); cell.font = Font(bold=True, color=dark)
    ws.cell(total_row, 1).alignment = Alignment(horizontal="right")
    ws.cell(total_row, 8).number_format = number_fmt; ws.cell(total_row, 9).number_format = number_fmt

    sign_row = total_row + 3
    ws.merge_cells(start_row=sign_row, start_column=7, end_row=sign_row, end_column=9)
    ws.cell(sign_row, 7, f"Ngày {datetime.now().day} tháng {datetime.now().month} năm {datetime.now().year}")
    ws.cell(sign_row, 7).alignment = Alignment(horizontal="center")
    for col, title in ((1, "Khách hàng"), (4, "Người lập biểu"), (7, "TM Cửa hàng")):
        ws.merge_cells(start_row=sign_row+1, start_column=col, end_row=sign_row+1, end_column=col+2)
        ws.cell(sign_row+1, col, title).font = Font(bold=True)
        ws.cell(sign_row+1, col).alignment = Alignment(horizontal="center")
        ws.merge_cells(start_row=sign_row+2, start_column=col, end_row=sign_row+2, end_column=col+2)
        ws.cell(sign_row+2, col, "(Ký, họ tên)").font = Font(italic=True)
        ws.cell(sign_row+2, col).alignment = Alignment(horizontal="center")

    ws.auto_filter.ref = f"A11:I{max(11, total_row-1)}"
    ws.print_area = f"A1:I{sign_row+6}"
    wb.save(output_path)
    return output_path, report
