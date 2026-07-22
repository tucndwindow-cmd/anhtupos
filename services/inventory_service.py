from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

from database import get_products, update_stock, update_product, get_connection



def _ensure_inventory_pro_schema(conn=None):
    """Schema được quản lý tập trung bởi core.migrations."""
    return None

def product_barcodes(product_id):
    _ensure_inventory_pro_schema()
    conn = get_connection()
    try:
        return [
            dict(row)
            for row in conn.execute(
                """
                SELECT * FROM product_barcodes
                WHERE product_id=?
                ORDER BY id
                """,
                (int(product_id),),
            ).fetchall()
        ]
    finally:
        conn.close()


def add_product_barcode(
    product_id,
    barcode,
    label="",
    unit_name="",
    unit_ratio=1,
):
    _ensure_inventory_pro_schema()
    code = str(barcode or "").strip()
    if not code:
        raise ValueError("Mã vạch không được để trống.")
    conn = get_connection()
    try:
        product = conn.execute(
            "SELECT id, name, barcode FROM products WHERE id=?",
            (int(product_id),),
        ).fetchone()
        if not product:
            raise ValueError("Không tìm thấy sản phẩm.")
        duplicate_main = conn.execute(
            "SELECT id, name FROM products WHERE barcode=? AND id<>?",
            (code, int(product_id)),
        ).fetchone()
        if duplicate_main:
            raise ValueError(
                f"Mã vạch đang thuộc sản phẩm {duplicate_main['name']}."
            )
        conn.execute(
            """
            INSERT INTO product_barcodes(
                product_id, barcode, label, unit_name, unit_ratio
            ) VALUES(?,?,?,?,?)
            """,
            (
                int(product_id),
                code,
                str(label or "").strip(),
                str(unit_name or "").strip(),
                max(float(unit_ratio or 1), 0.000001),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_product_barcode(barcode_id):
    _ensure_inventory_pro_schema()
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM product_barcodes WHERE id=?",
            (int(barcode_id),),
        )
        conn.commit()
    finally:
        conn.close()


def find_inventory_product_by_barcode(code):
    _ensure_inventory_pro_schema()
    value = str(code or "").strip()
    if not value:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT p.*, 1.0 AS barcode_ratio,
                   COALESCE(p.unit,'') AS barcode_unit,
                   'Mã chính' AS barcode_label
            FROM products p
            WHERE p.barcode=? OR p.sku=?
            LIMIT 1
            """,
            (value, value),
        ).fetchone()
        if row:
            return dict(row)
        row = conn.execute(
            """
            SELECT p.*, pb.unit_ratio AS barcode_ratio,
                   COALESCE(NULLIF(pb.unit_name,''),p.unit) AS barcode_unit,
                   pb.label AS barcode_label
            FROM product_barcodes pb
            JOIN products p ON p.id=pb.product_id
            WHERE pb.barcode=?
            LIMIT 1
            """,
            (value,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def inventory_forecast_rows(days=30):
    _ensure_inventory_pro_schema()
    days = max(1, int(days or 30))
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                p.id, p.name, p.sku, p.category,
                COALESCE(p.stock,0) AS stock,
                COALESCE(p.min_stock,5) AS min_stock,
                COALESCE(p.unit,'') AS unit,
                COALESCE(SUM(
                    CASE WHEN date(s.created_at)>=date('now', ?)
                         AND lower(COALESCE(s.status,'completed')) NOT IN
                             ('cancelled','deleted','draft','held','pending')
                         THEN si.quantity * COALESCE(si.stock_ratio,1)
                         ELSE 0 END
                ),0) AS sold_period
            FROM products p
            LEFT JOIN sale_items si ON si.product_id=p.id
            LEFT JOIN sales s ON s.id=si.sale_id
            WHERE COALESCE(p.is_active,1)=1
            GROUP BY p.id
            ORDER BY p.name
            """,
            (f"-{days - 1} days",),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            stock = float(item.get("stock") or 0)
            sold = float(item.get("sold_period") or 0)
            daily = sold / days
            days_left = stock / daily if daily > 0 and stock > 0 else (
                0 if stock <= 0 else None
            )
            target = max(
                float(item.get("min_stock") or 0) * 2,
                daily * 14,
            )
            recommended = max(0.0, target - stock)
            item.update(
                {
                    "avg_daily_sales": daily,
                    "days_left": days_left,
                    "recommended_order": recommended,
                    "forecast_status": (
                        "Hết hàng"
                        if stock <= 0
                        else "Cần nhập ngay"
                        if days_left is not None and days_left <= 3
                        else "Sắp cần nhập"
                        if days_left is not None and days_left <= 7
                        else "Ổn định"
                    ),
                }
            )
            result.append(item)
        result.sort(
            key=lambda row: (
                0 if row["forecast_status"] == "Hết hàng" else
                1 if row["forecast_status"] == "Cần nhập ngay" else
                2 if row["forecast_status"] == "Sắp cần nhập" else 3,
                row["days_left"] if row["days_left"] is not None else 999999,
            )
        )
        return result
    finally:
        conn.close()


def list_inventory_movements_filtered(
    product_id=None,
    movement_type="",
    username="",
    start_date="",
    end_date="",
    keyword="",
    limit=5000,
):
    _ensure_inventory_pro_schema()
    conn = get_connection()
    try:
        where = ["1=1"]
        params = []
        if product_id is not None:
            where.append("product_id=?")
            params.append(int(product_id))
        if movement_type:
            where.append("movement_type=?")
            params.append(str(movement_type))
        if username:
            where.append("created_by=?")
            params.append(str(username))
        if start_date:
            where.append("date(created_at)>=date(?)")
            params.append(str(start_date))
        if end_date:
            where.append("date(created_at)<=date(?)")
            params.append(str(end_date))
        if keyword:
            like = f"%{keyword.strip()}%"
            where.append(
                "(product_name LIKE ? OR reference_number LIKE ? OR reason LIKE ?)"
            )
            params.extend([like, like, like])
        params.append(int(limit))
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM inventory_movements WHERE "
                + " AND ".join(where)
                + " ORDER BY id DESC LIMIT ?",
                params,
            ).fetchall()
        ]
    finally:
        conn.close()


def export_inventory_movements_excel(rows, output_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Nhat ky kho"
    headers = [
        "STT", "Thời gian", "Sản phẩm", "Loại", "Chứng từ",
        "Tồn trước", "Thay đổi", "Tồn sau", "Người thao tác", "Lý do",
    ]
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws.cell(1, 1, "NHẬT KÝ BIẾN ĐỘNG KHO")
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
    for index, row in enumerate(reversed(rows), 1):
        values = [
            index, row.get("created_at", ""), row.get("product_name", ""),
            row.get("movement_type", ""), row.get("reference_number", ""),
            row.get("quantity_before", 0), row.get("quantity_change", 0),
            row.get("quantity_after", 0), row.get("created_by", ""),
            row.get("reason", ""),
        ]
        excel_row = index + 3
        for col, value in enumerate(values, 1):
            cell = ws.cell(excel_row, col, value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    widths = [7, 20, 28, 18, 18, 13, 13, 13, 18, 38]
    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:J{max(3, ws.max_row)}"
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path

def _num(value, default=0):
    try:
        return float(value or 0)
    except Exception:
        return default


def list_inventory(keyword="", low_only=False, limit=5000):
    products = get_products(search=keyword, limit=limit)
    rows = []
    for p in products:
        stock = _num(p.get("stock"))
        min_stock = _num(p.get("min_stock"), 5)
        cost_price = _num(p.get("cost_price"))
        selling_price = _num(p.get("selling_price"))
        status = (
            "Âm kho" if stock < 0
            else "Hết hàng" if stock == 0
            else "Sắp hết" if stock <= min_stock
            else "Đủ hàng"
        )
        row = dict(p)
        row.update({
            "stock": stock,
            "min_stock": min_stock,
            "cost_price": cost_price,
            "selling_price": selling_price,
            "inventory_value": stock * cost_price,
            "retail_value": stock * selling_price,
            "status_text": status,
        })
        if low_only and status != "Sắp hết":
            continue
        rows.append(row)
    return rows


def inventory_summary(keyword=""):
    rows = list_inventory(keyword=keyword, low_only=False)
    total_products = len(rows)
    total_stock = sum(_num(r.get("stock")) for r in rows)
    total_value = sum(_num(r.get("inventory_value")) for r in rows)
    low_count = sum(1 for r in rows if r.get("status_text") == "Sắp hết")
    out_count = sum(1 for r in rows if r.get("status_text") == "Hết hàng")
    negative_count = sum(1 for r in rows if r.get("status_text") == "Âm kho")
    return {
        "total_products": total_products,
        "total_stock": total_stock,
        "total_value": total_value,
        "low_count": low_count,
        "out_count": out_count,
        "negative_count": negative_count,
    }


def _record_movement(conn, product, before, after, movement_type="adjustment", reason="", reference_number="", created_by=""):
    conn.execute(
        """INSERT INTO inventory_movements(
            product_id, product_name, movement_type, reference_number,
            quantity_before, quantity_change, quantity_after, reason, created_by
        ) VALUES(?,?,?,?,?,?,?,?,?)""",
        (product.get("id"), product.get("name", ""), movement_type, reference_number,
         before, after - before, after, reason, created_by),
    )


def set_product_stock(product_id, new_stock, reason="Điều chỉnh trực tiếp", created_by=""):
    from services.auth_service import has_permission, current_user
    if not has_permission("adjust_stock"): raise PermissionError("Chỉ Admin mới được điều chỉnh tồn kho trực tiếp.")
    created_by = created_by or current_user().username
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy sản phẩm.")
        product = dict(row)
        before = _num(product.get("stock"))
        after = max(0, _num(new_stock))
        conn.execute("UPDATE products SET stock=? WHERE id=?", (after, product_id))
        _record_movement(conn, product, before, after, "manual_set", reason, created_by=created_by)
        conn.commit()
        from services.activity_service import log_activity
        log_activity("Điều chỉnh tồn kho", f"{product.get('name','')}: {before:g} → {after:g}. {reason}", "inventory", "product", product_id, {"stock": before}, {"stock": after})
        return after
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def adjust_product_stock(product, quantity_change, reason="", created_by=""):
    from services.auth_service import has_permission, current_user
    if not has_permission("adjust_stock"): raise PermissionError("Chỉ Admin mới được điều chỉnh tồn kho.")
    created_by = created_by or current_user().username
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM products WHERE id=?", (product["id"],)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy sản phẩm.")
        fresh = dict(row)
        before = _num(fresh.get("stock"))
        after = max(0, before + _num(quantity_change))
        conn.execute("UPDATE products SET stock=? WHERE id=?", (after, product["id"]))
        _record_movement(conn, fresh, before, after, "manual_adjust", reason or "Điều chỉnh tăng/giảm", created_by=created_by)
        conn.commit()
        return after
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_inventory_movements(product_id=None, limit=500):
    conn = get_connection()
    try:
        sql = "SELECT * FROM inventory_movements"
        params = []
        if product_id is not None:
            sql += " WHERE product_id=?"
            params.append(product_id)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def apply_stocktake(items, note="", created_by=""):
    from services.auth_service import has_permission, current_user
    if not has_permission("stocktake"): raise PermissionError("Chỉ Admin mới được chốt kiểm kê kho.")
    created_by = created_by or current_user().username
    valid = []
    for item in items:
        actual = max(0, _num(item.get("actual_qty")))
        system = _num(item.get("system_qty"))
        valid.append({**item, "actual_qty": actual, "system_qty": system, "difference_qty": actual-system})
    if not valid:
        raise ValueError("Phiên kiểm kê không có sản phẩm.")
    number = "KK" + datetime.now().strftime("%Y%m%d%H%M%S")
    conn = get_connection()
    try:
        changed = sum(1 for i in valid if abs(i["difference_qty"]) > 1e-9)
        cur = conn.execute("INSERT INTO stocktakes(stocktake_number,note,total_items,changed_items,created_by) VALUES(?,?,?,?,?)",
                           (number, note, len(valid), changed, created_by))
        sid = cur.lastrowid
        for item in valid:
            conn.execute("INSERT INTO stocktake_items(stocktake_id,product_id,product_name,system_qty,actual_qty,difference_qty,reason) VALUES(?,?,?,?,?,?,?)",
                         (sid,item["product_id"],item.get("product_name",""),item["system_qty"],item["actual_qty"],item["difference_qty"],item.get("reason","")))
            if abs(item["difference_qty"]) > 1e-9:
                row = conn.execute("SELECT * FROM products WHERE id=?", (item["product_id"],)).fetchone()
                if row:
                    product = dict(row)
                    before = _num(product.get("stock"))
                    conn.execute("UPDATE products SET stock=? WHERE id=?", (item["actual_qty"], item["product_id"]))
                    _record_movement(conn, product, before, item["actual_qty"], "stocktake", item.get("reason") or note or "Kiểm kê", number, created_by)
        conn.commit()
        return {"stocktake_number": number, "total_items": len(valid), "changed_items": changed}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_stocktakes(limit=100):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM stocktakes ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()]
    finally:
        conn.close()


def set_min_stock(product, min_stock):
    data = dict(product)
    data["min_stock"] = float(min_stock or 0)
    update_product(product["id"], data)


def export_inventory_excel(path, keyword="", low_only=False):
    rows = list_inventory(keyword=keyword, low_only=low_only)
    wb = Workbook()
    ws = wb.active
    ws.title = "Ton kho"

    title = "BÁO CÁO TỒN KHO" if not low_only else "BÁO CÁO HÀNG SẮP HẾT"
    ws.merge_cells("A1:K1")
    cell = ws["A1"]
    cell.value = title
    cell.font = Font(size=16, bold=True, color="FFFFFF")
    cell.fill = PatternFill(fill_type="solid", fgColor="1F4E78")
    cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    ws["A2"] = "Ngày xuất"
    ws["B2"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    headers = [
        "STT", "Tên sản phẩm", "SKU", "Mã vạch", "Danh mục", "Tồn kho",
        "Tồn tối thiểu", "ĐVT", "Giá nhập", "Giá trị tồn", "Trạng thái"
    ]
    header_row = 4
    fill = PatternFill(fill_type="solid", fgColor="D9EAD3")
    font = Font(bold=True)
    thin = Side(style="thin", color="B7B7B7")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, header in enumerate(headers, start=1):
        c = ws.cell(row=header_row, column=col, value=header)
        c.fill = fill
        c.font = font
        c.border = border
        c.alignment = Alignment(horizontal="center")

    total_qty = 0
    total_value = 0
    for idx, item in enumerate(rows, start=1):
        values = [
            idx,
            item.get("name", ""),
            item.get("sku", ""),
            item.get("barcode", ""),
            item.get("category", ""),
            item.get("stock", 0),
            item.get("min_stock", 0),
            item.get("unit", ""),
            item.get("cost_price", 0),
            item.get("inventory_value", 0),
            item.get("status_text", ""),
        ]
        row_num = header_row + idx
        total_qty += _num(item.get("stock"))
        total_value += _num(item.get("inventory_value"))
        for col, value in enumerate(values, start=1):
            c = ws.cell(row=row_num, column=col, value=value)
            c.border = border
            if col in (9, 10):
                c.number_format = '#,##0 "đ"'
            if col in (1, 6, 7):
                c.alignment = Alignment(horizontal="center")

    summary_row = header_row + len(rows) + 2
    ws.cell(row=summary_row, column=1, value="Tổng sản phẩm").font = Font(bold=True)
    ws.cell(row=summary_row, column=2, value=len(rows))
    ws.cell(row=summary_row + 1, column=1, value="Tổng tồn kho").font = Font(bold=True)
    ws.cell(row=summary_row + 1, column=2, value=total_qty)
    ws.cell(row=summary_row + 2, column=1, value="Tổng giá trị tồn").font = Font(bold=True)
    ws.cell(row=summary_row + 2, column=2, value=total_value).number_format = '#,##0 "đ"'

    for column_cells in ws.columns:
        length = 0
        col_letter = get_column_letter(column_cells[0].column)
        for c in column_cells:
            if c.value is not None:
                length = max(length, len(str(c.value)))
        ws.column_dimensions[col_letter].width = min(max(length + 3, 12), 42)

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
