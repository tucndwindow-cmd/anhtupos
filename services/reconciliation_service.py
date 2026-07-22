from __future__ import annotations

from database import get_connection


def _f(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def invoice_reconciliation(invoice_id: int) -> dict:
    """Đối soát một hóa đơn theo doanh thu/giá vốn/lợi nhuận sau trả hàng.

    Không sửa dữ liệu. Kết quả dùng để kiểm thử, chẩn đoán và báo cáo quản trị.
    """
    conn = get_connection()
    try:
        sale = conn.execute("SELECT * FROM sales WHERE id=?", (int(invoice_id),)).fetchone()
        if not sale:
            raise ValueError("Không tìm thấy hóa đơn cần đối soát.")

        returned = conn.execute(
            """
            SELECT COALESCE(SUM(sri.refund_amount),0) AS refund_amount,
                   COALESCE(SUM(sri.quantity * sri.stock_ratio * si.cost_price),0) AS returned_cost,
                   COALESCE(SUM(sri.quantity * sri.stock_ratio),0) AS returned_base_qty
            FROM sales_return_items sri
            JOIN sales_returns sr ON sr.id=sri.return_id
            JOIN sale_items si ON si.id=sri.sale_item_id
            WHERE sr.sale_id=?
            """,
            (int(invoice_id),),
        ).fetchone()

        gross_revenue = _f(sale["total_amount"])
        gross_cost = _f(sale["total_cost"])
        refund_amount = _f(returned["refund_amount"])
        returned_cost = _f(returned["returned_cost"])
        net_revenue = gross_revenue - refund_amount
        net_cost = gross_cost - returned_cost
        net_profit = net_revenue - net_cost

        stored_returned = _f(sale["returned_amount"]) if "returned_amount" in sale.keys() else 0.0
        issues = []
        if abs(stored_returned - refund_amount) > 0.01:
            issues.append("returned_amount không khớp tổng phiếu trả hàng")
        if net_revenue < -0.01 or net_cost < -0.01:
            issues.append("Giá trị ròng âm bất thường")

        return {
            "invoice_id": int(sale["id"]),
            "invoice_number": sale["invoice_number"],
            "status": sale["status"],
            "gross_revenue": gross_revenue,
            "gross_cost": gross_cost,
            "gross_profit": _f(sale["profit"]),
            "refund_amount": refund_amount,
            "returned_cost": returned_cost,
            "returned_base_qty": _f(returned["returned_base_qty"]),
            "net_revenue": net_revenue,
            "net_cost": net_cost,
            "net_profit": net_profit,
            "is_balanced": not issues,
            "issues": issues,
        }
    finally:
        conn.close()


def system_financial_snapshot() -> dict:
    """Ảnh chụp đối soát tổng hợp, chỉ đọc và không thay đổi database."""
    conn = get_connection()
    try:
        sales = conn.execute(
            """
            SELECT COALESCE(SUM(total_amount),0) gross_revenue,
                   COALESCE(SUM(total_cost),0) gross_cost,
                   COALESCE(SUM(profit),0) gross_profit
            FROM sales
            WHERE COALESCE(status,'') NOT IN ('cancelled','deleted')
            """
        ).fetchone()
        returns = conn.execute(
            """
            SELECT COALESCE(SUM(sri.refund_amount),0) refund_amount,
                   COALESCE(SUM(sri.quantity * sri.stock_ratio * si.cost_price),0) returned_cost
            FROM sales_return_items sri
            JOIN sale_items si ON si.id=sri.sale_item_id
            """
        ).fetchone()
        debts = conn.execute(
            """
            SELECT
              (SELECT COALESCE(SUM(remaining_amount),0) FROM customer_debts) customer_remaining,
              (SELECT COALESCE(SUM(remaining_amount),0) FROM supplier_debts) supplier_remaining
            """
        ).fetchone()
        cashbook = conn.execute(
            """
            SELECT
              COALESCE(SUM(CASE WHEN transaction_type='receipt' AND status='active' THEN amount ELSE 0 END),0) receipts,
              COALESCE(SUM(CASE WHEN transaction_type='payment' AND status='active' THEN amount ELSE 0 END),0) payments,
              COALESCE(SUM(CASE WHEN transaction_type='receipt' AND payment_method='cash' AND status='active' THEN amount ELSE 0 END),0) cash_receipts,
              COALESCE(SUM(CASE WHEN transaction_type='payment' AND payment_method='cash' AND status='active' THEN amount ELSE 0 END),0) cash_payments
            FROM cashbook_transactions
            """
        ).fetchone()
        stock = conn.execute(
            "SELECT COALESCE(SUM(stock),0) qty, COALESCE(SUM(stock*cost_price),0) value FROM products"
        ).fetchone()

        gross_revenue = _f(sales["gross_revenue"])
        gross_cost = _f(sales["gross_cost"])
        refund_amount = _f(returns["refund_amount"])
        returned_cost = _f(returns["returned_cost"])
        return {
            "gross_revenue": gross_revenue,
            "gross_cost": gross_cost,
            "gross_profit": _f(sales["gross_profit"]),
            "refund_amount": refund_amount,
            "returned_cost": returned_cost,
            "net_revenue": gross_revenue - refund_amount,
            "net_cost": gross_cost - returned_cost,
            "net_profit": (gross_revenue - refund_amount) - (gross_cost - returned_cost),
            "customer_debt_remaining": _f(debts["customer_remaining"]),
            "supplier_debt_remaining": _f(debts["supplier_remaining"]),
            "cashbook_receipts": _f(cashbook["receipts"]),
            "cashbook_payments": _f(cashbook["payments"]),
            "cashbook_net": _f(cashbook["receipts"]) - _f(cashbook["payments"]),
            "cash_receipts": _f(cashbook["cash_receipts"]),
            "cash_payments": _f(cashbook["cash_payments"]),
            "stock_quantity": _f(stock["qty"]),
            "stock_value": _f(stock["value"]),
        }
    finally:
        conn.close()
