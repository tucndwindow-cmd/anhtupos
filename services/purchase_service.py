from database import get_connection, get_products, get_suppliers, create_purchase, get_purchases, get_purchase_items


def money(value):
    try:
        return f"{float(value):,.0f} đ"
    except Exception:
        return "0 đ"


def list_products(keyword="", limit=200):
    return get_products(search=keyword.strip(), limit=limit)


def list_suppliers(keyword=""):
    return get_suppliers(search=keyword.strip())


def make_purchase(supplier, items):
    if not supplier:
        raise ValueError("Vui lòng chọn nhà cung cấp.")
    if not items:
        raise ValueError("Phiếu nhập chưa có sản phẩm.")
    number = create_purchase(supplier["id"], supplier["name"], items)
    try:
        from services.supplier_service import sync_all_suppliers
        sync_all_suppliers()
    except Exception:
        pass
    return number


def list_purchases(limit=500):
    return get_purchases(limit=limit)


def purchase_items(purchase_id):
    return get_purchase_items(purchase_id)


def delete_purchase_with_stock_restore(purchase_id):
    """Xóa phiếu nhập và trừ lại tồn kho bằng một giao dịch an toàn."""
    from services.auth_service import has_permission
    from services.hkd_accounting_service import (
        assert_accounting_date_open,
        purchase_book_date,
    )
    if not has_permission("delete_purchase"):
        raise PermissionError("Chỉ Admin mới được xóa phiếu nhập.")
    purchase_date = purchase_book_date(purchase_id)
    assert_accounting_date_open(
        purchase_date,
        "xóa phiếu nhập và hoàn tồn kho",
    )
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM purchase_orders WHERE id=?", (purchase_id,))
        po = c.fetchone()
        c.execute("SELECT * FROM purchase_items WHERE purchase_id=?", (purchase_id,))
        items = c.fetchall()

        for item in items:
            c.execute("SELECT COALESCE(stock,0) FROM products WHERE id=?", (item["product_id"],))
            row = c.fetchone()
            current_stock = float(row[0] or 0) if row else 0
            qty = float(item["quantity"] or 0)
            if current_stock < qty:
                raise ValueError(
                    f"Không thể xóa phiếu nhập vì tồn kho hiện tại của '{item['product_name']}' "
                    f"chỉ còn {current_stock:g}, nhỏ hơn số lượng cần trừ {qty:g}."
                )
            c.execute(
                "UPDATE products SET stock=stock-? WHERE id=?",
                (qty, item["product_id"]),
            )

        c.execute("DELETE FROM purchase_items WHERE purchase_id=?", (purchase_id,))
        c.execute("DELETE FROM purchase_orders WHERE id=?", (purchase_id,))
        conn.commit()

        try:
            from services.activity_service import log_activity
            code = po["purchase_number"] if po else purchase_id
            log_activity("Xóa phiếu nhập", str(code))
        except Exception:
            pass
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def purchase_stats():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*), COALESCE(SUM(total_amount),0) FROM purchase_orders")
    count, total = c.fetchone()
    c.execute("SELECT COUNT(*) FROM purchase_items")
    items = c.fetchone()[0] or 0
    conn.close()
    return {"orders": count or 0, "total": total or 0, "items": items}
