from database import (
    get_products,
    create_sale,
    search_invoices,
    get_sale_items,
    get_customers,
)


def _active_only(products):
    """Chỉ đưa sản phẩm đang bán sang màn hình bán hàng."""
    return [p for p in products if int(p.get("is_active", 1) or 1) == 1]


def search_products(keyword="", limit=100):
    return _active_only(get_products(search=keyword, limit=limit))


def find_product_by_barcode(code):
    from services.inventory_service import find_inventory_product_by_barcode
    product = find_inventory_product_by_barcode(code)
    if product and int(product.get("is_active", 1) or 1) == 1:
        return product
    return None


def find_customer(keyword):
    return get_customers(keyword)


def _ensure_payment_split_schema():
    """Schema được quản lý tập trung bởi core.migrations."""
    return None

def _normalize_payment_splits(payment_splits, payment_method, total):
    normalized = []
    for item in payment_splits or []:
        amount = max(0.0, float(item.get("amount") or 0))
        if amount > 0:
            normalized.append({
                "method": str(item.get("method") or "cash"),
                "amount": amount,
            })
    if not normalized:
        normalized = [{"method": str(payment_method or "cash"), "amount": float(total or 0)}]
    return normalized


def _insert_payment_splits(conn, sale_id, invoice_number, splits):
    conn.execute("DELETE FROM sale_payment_splits WHERE sale_id=?", (sale_id,))
    for split in splits:
        conn.execute(
            """INSERT INTO sale_payment_splits(
                sale_id, invoice_number, payment_method, amount
            ) VALUES(?,?,?,?)""",
            (sale_id, str(invoice_number), split["method"], split["amount"]),
        )


def save_payment_splits(invoice_number, splits):
    from database import get_connection
    _ensure_payment_split_schema()
    conn = get_connection()
    try:
        sale = conn.execute(
            "SELECT id FROM sales WHERE invoice_number=?", (str(invoice_number),)
        ).fetchone()
        if not sale:
            raise ValueError("Không tìm thấy hóa đơn để lưu thanh toán.")
        _insert_payment_splits(conn, int(sale["id"]), invoice_number, splits or [])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def invoice_payment_splits(invoice_id):
    from database import get_connection
    _ensure_payment_split_schema()
    conn = get_connection()
    try:
        return [dict(row) for row in conn.execute(
            "SELECT * FROM sale_payment_splits WHERE sale_id=? ORDER BY id",
            (int(invoice_id),),
        ).fetchall()]
    finally:
        conn.close()


def create_invoice(cart, total, cost, payment_method="cash", customer=None, note="",
                   original_amount=None, discount_amount=0, paid_amount=0,
                   change_amount=0, payment_splits=None):
    """Hoàn tất đơn hàng bằng một transaction nguyên tử.

    Hóa đơn, chi tiết, tồn kho, thanh toán, khách hàng, điểm, ca bán hàng và
    công nợ hoặc cùng thành công, hoặc cùng rollback khi có bất kỳ lỗi nào.
    """
    from database import get_connection, get_vietnam_time
    from services.auth_service import current_user

    _ensure_payment_split_schema()
    # Tương thích luồng cũ: bán công nợ có thể truyền paid_amount nhưng chưa
    # truyền payment_splits. Khi đó phần đã trả được ghi nhận là tiền mặt và
    # chỉ phần còn lại mới trở thành công nợ.
    effective_splits = payment_splits
    if not payment_splits and str(payment_method or "").lower() == "debt":
        paid_now = min(max(0.0, float(paid_amount or 0)), float(total or 0))
        remaining_debt = max(0.0, float(total or 0) - paid_now)
        effective_splits = []
        if paid_now > 0:
            effective_splits.append({"method": "cash", "amount": paid_now})
        if remaining_debt > 0:
            effective_splits.append({"method": "debt", "amount": remaining_debt})

    normalized_splits = _normalize_payment_splits(effective_splits, payment_method, total)
    split_total = round(sum(x["amount"] for x in normalized_splits), 2)
    expected_total = round(float(total or 0), 2)
    if abs(split_total - expected_total) > 0.01:
        raise ValueError(
            f"Tổng các hình thức thanh toán ({split_total:,.0f} đ) "
            f"không khớp tổng hóa đơn ({expected_total:,.0f} đ)."
        )
    if any(x["method"] == "debt" for x in normalized_splits) and not customer:
        raise ValueError("Bán công nợ bắt buộc phải chọn khách hàng.")

    conn = get_connection()
    invoice_no = ""
    try:
        conn.execute("BEGIN IMMEDIATE")
        user = current_user()
        customer_name = customer.get("name") if customer else "Khách lẻ"
        invoice_no = create_sale(
            cart, total, cost,
            payment_method=payment_method,
            customer_name=customer_name,
            note=note,
            original_amount=original_amount,
            discount_amount=discount_amount,
            paid_amount=paid_amount,
            change_amount=change_amount,
            conn=conn,
        )
        sale = conn.execute(
            "SELECT id FROM sales WHERE invoice_number=?", (invoice_no,)
        ).fetchone()
        if not sale:
            raise RuntimeError("Không đọc lại được hóa đơn vừa tạo.")
        sale_id = int(sale["id"])
        _insert_payment_splits(conn, sale_id, invoice_no, normalized_splits)

        if customer:
            customer_id = int(customer["id"])
            conn.execute(
                "UPDATE sales SET customer_id=? WHERE id=?", (customer_id, sale_id)
            )
            # Tích điểm ngay trong transaction, không mở kết nối phụ.
            from services.customer_service import POINTS_PER_AMOUNT
            points = int(float(total or 0) // POINTS_PER_AMOUNT)
            if points > 0:
                existing = conn.execute(
                    """SELECT id FROM customer_point_transactions
                       WHERE customer_id=? AND reference_type='sale'
                         AND reference_id=? AND transaction_type='earn'""",
                    (customer_id, invoice_no),
                ).fetchone()
                if not existing:
                    conn.execute(
                        """INSERT INTO customer_point_transactions(
                            customer_id, transaction_type, points, amount_reference,
                            reference_type, reference_id, note, created_by, created_at
                        ) VALUES(?,?,?,?,?,?,?,?,?)""",
                        (customer_id, "earn", points, float(total or 0), "sale",
                         invoice_no, f"Tích điểm từ hóa đơn {invoice_no}",
                         user.username, get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")),
                    )
                    conn.execute(
                        "UPDATE customers SET points=MAX(COALESCE(points,0)+?,0) WHERE id=?",
                        (points, customer_id),
                    )

        # Gắn hóa đơn vào ca hiện tại bằng chính kết nối đang giao dịch.
        session = conn.execute(
            """SELECT id FROM cash_sessions
               WHERE username=? AND status='open' ORDER BY id DESC LIMIT 1""",
            (user.username,),
        ).fetchone()
        conn.execute(
            "UPDATE sales SET cashier_username=?, cash_session_id=? WHERE id=?",
            (user.username, int(session["id"]) if session else None, sale_id),
        )

        debt_amount = sum(x["amount"] for x in normalized_splits if x["method"] == "debt")
        if debt_amount > 0:
            customer_id = int(customer["id"])
            already_paid = max(0.0, float(total or 0) - debt_amount)
            conn.execute(
                """INSERT INTO customer_debts(
                    customer_id, customer_name, invoice_number, total_amount,
                    paid_amount, remaining_amount, note, created_at
                ) VALUES(?,?,?,?,?,?,?,?)""",
                (customer_id, str(customer.get("name") or "").strip(), invoice_no,
                 float(total or 0), already_paid, debt_amount,
                 (note or "Công nợ phát sinh từ bán hàng").strip(),
                 get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")),
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    # Các tác vụ đồng bộ/cache không được phép làm hỏng giao dịch đã hoàn tất.
    if customer:
        try:
            from services.customer_service import sync_all_customers
            sync_all_customers()
        except Exception:
            pass
    try:
        from services.activity_service import log_activity
        log_activity(
            "Tạo hóa đơn",
            f"{invoice_no} - {float(total or 0):,.0f} đ",
            "sales", "sale", invoice_no,
        )
    except Exception:
        pass

    invoices = search_invoices(invoice_no)
    return invoice_no, invoices[0] if invoices else None


def product_units(product):
    units = []
    unit1 = product.get("unit") or "cái"
    units.append({"name": unit1, "ratio": 1, "price": float(product.get("selling_price", 0) or 0)})
    unit2 = product.get("unit2_name") or ""
    if unit2:
        units.append({"name": unit2, "ratio": float(product.get("unit2_qty", 1) or 1), "price": float(product.get("unit2_price", 0) or 0)})
    unit3 = product.get("unit3_name") or ""
    if unit3:
        units.append({"name": unit3, "ratio": float(product.get("unit3_qty", 1) or 1), "price": float(product.get("unit3_price", 0) or 0)})
    return units


def invoice_items(invoice_id: int):
    return get_sale_items(invoice_id)
