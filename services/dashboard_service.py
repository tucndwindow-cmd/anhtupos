from __future__ import annotations

from datetime import datetime, timedelta

from database import get_connection


def money(value):
    try:
        return f"{int(round(float(value or 0))):,} đ"
    except Exception:
        return "0 đ"


def _table_exists(conn, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def _column_exists(conn, table_name: str, column_name: str) -> bool:
    if not _table_exists(conn, table_name):
        return False
    return any(
        str(row["name"]) == column_name
        for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    )


def _percent_change(current: float, previous: float) -> dict:
    current = float(current or 0)
    previous = float(previous or 0)
    difference = current - previous
    if abs(previous) < 0.000001:
        percent = 100.0 if current > 0 else 0.0
    else:
        percent = difference / abs(previous) * 100.0
    return {
        "current": current,
        "previous": previous,
        "difference": difference,
        "percent": percent,
        "direction": "up" if difference > 0 else "down" if difference < 0 else "flat",
    }


def _sales_metrics(conn, day: str) -> dict:
    returned_sql = (
        "COALESCE(returned_amount,0)"
        if _column_exists(conn, "sales", "returned_amount")
        else "0"
    )
    row = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(total_amount - {returned_sql}), 0) AS revenue,
            COALESCE(SUM(profit), 0) AS profit,
            COUNT(*) AS orders
        FROM sales
        WHERE date(created_at)=date(?)
          AND lower(COALESCE(status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        """,
        (day,),
    ).fetchone()
    revenue = float(row["revenue"] or 0)
    profit = float(row["profit"] or 0)
    orders = int(row["orders"] or 0)
    return {
        "revenue": revenue,
        "profit": profit,
        "orders": orders,
        "average_order": revenue / orders if orders else 0.0,
    }


def _weekly_revenue(conn, days_count=7) -> list[dict]:
    days = []
    start = datetime.now() - timedelta(days=days_count - 1)
    for index in range(days_count):
        day = start + timedelta(days=index)
        days.append({
            "date": day.strftime("%Y-%m-%d"),
            "label": day.strftime("%d/%m"),
            "revenue": 0.0,
            "orders": 0,
        })

    returned_sql = (
        "COALESCE(returned_amount,0)"
        if _column_exists(conn, "sales", "returned_amount")
        else "0"
    )
    rows = conn.execute(
        f"""
        SELECT
            date(created_at) AS day,
            COALESCE(SUM(total_amount - {returned_sql}),0) AS revenue,
            COUNT(*) AS orders
        FROM sales
        WHERE date(created_at) >= date(?)
          AND lower(COALESCE(status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY date(created_at)
        ORDER BY day
        """,
        (days[0]["date"],),
    ).fetchall()
    by_day = {
        str(row["day"]): {
            "revenue": float(row["revenue"] or 0),
            "orders": int(row["orders"] or 0),
        }
        for row in rows
    }
    for item in days:
        item.update(by_day.get(item["date"], {}))
    return days


def _payment_mix(conn, start_date: str) -> list[dict]:
    labels = {
        "cash": "Tiền mặt",
        "bank": "Chuyển khoản",
        "transfer": "Chuyển khoản",
        "debt": "Công nợ",
        "card": "Thẻ",
    }
    returned_sql = (
        "COALESCE(returned_amount,0)"
        if _column_exists(conn, "sales", "returned_amount")
        else "0"
    )
    rows = conn.execute(
        f"""
        SELECT
            lower(COALESCE(payment_method,'cash')) AS method,
            COALESCE(SUM(total_amount - {returned_sql}),0) AS amount
        FROM sales
        WHERE date(created_at) >= date(?)
          AND lower(COALESCE(status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        GROUP BY lower(COALESCE(payment_method,'cash'))
        ORDER BY amount DESC
        """,
        (start_date,),
    ).fetchall()
    return [
        {
            "key": str(row["method"]),
            "label": labels.get(str(row["method"]), str(row["method"]).title()),
            "amount": float(row["amount"] or 0),
        }
        for row in rows
        if float(row["amount"] or 0) > 0
    ]


def _recent_activity(conn, limit=7) -> list[dict]:
    if not _table_exists(conn, "activity_logs"):
        return []
    rows = conn.execute(
        """
        SELECT created_at, username, action, detail, category, success
        FROM activity_logs
        ORDER BY id DESC
        LIMIT ?
        """,
        (int(limit),),
    ).fetchall()
    return [dict(row) for row in rows]


def _outstanding_debt(conn) -> dict:
    if not _table_exists(conn, "debts"):
        return {"count": 0, "amount": 0.0}
    columns = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(debts)").fetchall()
    }
    amount_expr = (
        "COALESCE(remaining_amount,0)"
        if "remaining_amount" in columns
        else "MAX(COALESCE(total_amount,0)-COALESCE(paid_amount,0),0)"
    )
    status_filter = (
        "AND lower(COALESCE(status,'open')) NOT IN ('paid','closed','cancelled')"
        if "status" in columns
        else ""
    )
    row = conn.execute(
        f"""
        SELECT COUNT(*) AS count, COALESCE(SUM({amount_expr}),0) AS amount
        FROM debts
        WHERE {amount_expr} > 0
        {status_filter}
        """
    ).fetchone()
    return {
        "count": int(row["count"] or 0),
        "amount": float(row["amount"] or 0),
    }


def _today_items_sold(conn, day: str) -> float:
    if not _table_exists(conn, "sale_items"):
        return 0.0
    row = conn.execute(
        """
        SELECT COALESCE(SUM(si.quantity),0) AS qty
        FROM sale_items si
        JOIN sales s ON s.id=si.sale_id
        WHERE date(s.created_at)=date(?)
          AND lower(COALESCE(s.status,'completed')) NOT IN
              ('cancelled','deleted','draft','held','pending')
        """,
        (day,),
    ).fetchone()
    return float(row["qty"] or 0)


def get_dashboard_summary():
    """Return a resilient, read-only operational snapshot for Dashboard Pro."""
    conn = get_connection()
    try:
        today_dt = datetime.now()
        today = today_dt.strftime("%Y-%m-%d")
        yesterday = (today_dt - timedelta(days=1)).strftime("%Y-%m-%d")

        current = _sales_metrics(conn, today)
        previous = _sales_metrics(conn, yesterday)

        customers = int(
            conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] or 0
        )
        products = int(
            conn.execute(
                "SELECT COUNT(*) FROM products WHERE COALESCE(is_active,1)=1"
            ).fetchone()[0] or 0
        )
        total_stock = float(
            conn.execute(
                "SELECT COALESCE(SUM(stock),0) FROM products "
                "WHERE COALESCE(is_active,1)=1"
            ).fetchone()[0] or 0
        )

        low_stock_count = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM products
                WHERE COALESCE(is_active,1)=1
                  AND COALESCE(stock,0) <= COALESCE(min_stock,5)
                """
            ).fetchone()[0] or 0
        )
        low_stock = [
            dict(row)
            for row in conn.execute(
                """
                SELECT name, sku, stock, min_stock
                FROM products
                WHERE COALESCE(is_active,1)=1
                  AND COALESCE(stock,0) <= COALESCE(min_stock,5)
                ORDER BY stock ASC, name ASC
                LIMIT 6
                """
            ).fetchall()
        ]

        returned_join = ""
        returned_expr = "0"
        if _table_exists(conn, "sales_return_items"):
            returned_join = (
                "LEFT JOIN sales_return_items sri "
                "ON sri.sale_item_id=si.id "
            )
            returned_expr = "COALESCE(SUM(sri.quantity),0)"

        top_products = [
            dict(row)
            for row in conn.execute(
                f"""
                SELECT
                    si.product_name,
                    COALESCE(SUM(si.quantity),0)-{returned_expr} AS qty,
                    COALESCE(SUM(si.subtotal),0) AS amount
                FROM sale_items si
                JOIN sales s ON s.id=si.sale_id
                {returned_join}
                WHERE date(s.created_at) >= date(?)
                  AND lower(COALESCE(s.status,'completed')) NOT IN
                      ('cancelled','deleted','draft','held','pending')
                GROUP BY si.product_name
                HAVING qty > 0
                ORDER BY qty DESC, amount DESC
                LIMIT 6
                """,
                ((today_dt - timedelta(days=29)).strftime("%Y-%m-%d"),),
            ).fetchall()
        ]

        weekly = _weekly_revenue(conn, 7)
        monthly = _weekly_revenue(conn, 30)
        payment_mix = _payment_mix(conn, weekly[0]["date"])
        debt = _outstanding_debt(conn)
        recent_activity = _recent_activity(conn, 7)
        items_sold = _today_items_sold(conn, today)

        return {
            "today": today,
            "updated_at": today_dt.strftime("%H:%M:%S"),
            "revenue": current["revenue"],
            "profit": current["profit"],
            "orders": current["orders"],
            "average_order": current["average_order"],
            "items_sold": items_sold,
            "customers": customers,
            "products": products,
            "total_stock": total_stock,
            "revenue_change": _percent_change(
                current["revenue"], previous["revenue"]
            ),
            "profit_change": _percent_change(
                current["profit"], previous["profit"]
            ),
            "orders_change": _percent_change(
                current["orders"], previous["orders"]
            ),
            "average_order_change": _percent_change(
                current["average_order"], previous["average_order"]
            ),
            "low_stock_count": low_stock_count,
            "low_stock": low_stock,
            "top_products": top_products,
            "weekly_revenue": weekly,
            "monthly_revenue": monthly,
            "payment_mix": payment_mix,
            "debt_count": debt["count"],
            "debt_amount": debt["amount"],
            "recent_activity": recent_activity,
        }
    finally:
        conn.close()
