from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="antu_pos_reconcile_")

from core.migrations import run_migrations
from database import add_product, get_products, get_connection
from services.auth_service import login
from services.customer_service import create_customer, list_customers
from services.supplier_service import create_supplier, list_suppliers
from services.purchase_service import make_purchase
from services.sales_service import create_invoice
from services.invoice_service import list_invoices, invoice_items, process_return
from services.debt_service import create_debt, list_debts, record_payment
from services.cash_session_service import open_session, active_session, shift_report_summary, close_session
from services.reconciliation_service import invoice_reconciliation, system_financial_snapshot


def eq(actual, expected, label, tolerance=0.01):
    if abs(float(actual) - float(expected)) > tolerance:
        raise AssertionError(f"{label}: {actual} != {expected}")


def product_payload():
    return {
        "name": "SP Doi Soat 82", "sku": "DS82", "category": "Test",
        "cost_price": 10000, "selling_price": 20000, "stock": 100,
        "min_stock": 5, "barcode": "", "unit": "cái",
        "unit2_name": "", "unit2_qty": 0, "unit2_price": 0,
        "unit3_name": "", "unit3_qty": 0, "unit3_price": 0,
        "image_url": "", "is_active": 1,
    }


def cart(product, qty):
    return [{
        "product_id": product["id"], "product_name": product["name"], "name": product["name"],
        "sku": product["sku"], "quantity": qty, "sale_unit": "cái", "unit": "cái",
        "stock_ratio": 1, "unit_price": 20000, "price": 20000,
        "cost_price": 10000, "subtotal": qty * 20000,
    }]


def main() -> int:
    try:
        run_migrations(create_backup=False)
        assert login("admin", "admin123")
        add_product(product_payload())
        product = next(p for p in get_products("DS82", 100) if p["sku"] == "DS82")
        create_customer("Khách đối soát 82", "0900000082")
        customer = next(c for c in list_customers("0900000082") if c["phone"] == "0900000082")
        create_supplier("NCC đối soát 82", "0910000082", "", "")
        supplier = next(s for s in list_suppliers("0910000082") if s["phone"] == "0910000082")

        open_session(100000, "Module 83")
        session = active_session()

        # Hóa đơn tiền mặt: bán 5, sau đó trả 2.
        inv_cash, sale_cash = create_invoice(cart(product, 5), 100000, 50000, "cash", customer, paid_amount=100000)
        cash_item = invoice_items(sale_cash["id"])[0]
        process_return(sale_cash["id"], [{"sale_item_id": cash_item["id"], "quantity": 2}], "cash", "Đối soát trả 2")
        rec = invoice_reconciliation(sale_cash["id"])
        eq(rec["net_revenue"], 60000, "Doanh thu ròng hóa đơn tiền mặt")
        eq(rec["net_cost"], 30000, "Giá vốn ròng hóa đơn tiền mặt")
        eq(rec["net_profit"], 30000, "Lợi nhuận ròng hóa đơn tiền mặt")
        assert rec["is_balanced"], rec["issues"]

        # Hóa đơn ghi nợ: trả trước 20.000, trả nợ thêm 20.000.
        inv_debt, sale_debt = create_invoice(cart(product, 3), 60000, 30000, "debt", customer, paid_amount=20000)
        debt = next(d for d in list_debts("customer", inv_debt) if d["reference_no"] == inv_debt)
        eq(debt["remaining_amount"], 40000, "Nợ sau bán")
        record_payment("customer", debt["id"], 20000, "cash", "Thu nợ lần 1")
        debt = next(d for d in list_debts("customer", inv_debt) if d["reference_no"] == inv_debt)
        eq(debt["remaining_amount"], 20000, "Nợ sau thu")

        # Nhập thêm 10 và tạo/trả công nợ NCC 50.000/10.000/20.000.
        make_purchase(supplier, [{
            "product_id": product["id"], "product_name": product["name"], "name": product["name"],
            "sku": product["sku"], "quantity": 10, "cost_price": 10000, "subtotal": 100000,
        }])
        create_debt("supplier", supplier["id"], supplier["name"], "PN82", 50000, 10000, "Đối soát NCC")
        supplier_debt = next(d for d in list_debts("supplier", "PN82") if d["reference_no"] == "PN82")
        record_payment("supplier", supplier_debt["id"], 20000, "cash", "Trả NCC")
        supplier_debt = next(d for d in list_debts("supplier", "PN82") if d["reference_no"] == "PN82")
        eq(supplier_debt["remaining_amount"], 20000, "Nợ NCC còn lại")

        product_after = next(p for p in get_products("DS82", 100) if p["sku"] == "DS82")
        # 100 - 5 + 2 - 3 + 10 = 104
        eq(product_after["stock"], 104, "Tồn kho cuối chuỗi")

        snapshot = system_financial_snapshot()
        eq(snapshot["gross_revenue"], 160000, "Doanh thu gộp")
        eq(snapshot["refund_amount"], 40000, "Tiền trả hàng")
        eq(snapshot["net_revenue"], 120000, "Doanh thu ròng")
        eq(snapshot["net_cost"], 60000, "Giá vốn ròng")
        eq(snapshot["net_profit"], 60000, "Lợi nhuận ròng")
        eq(snapshot["customer_debt_remaining"], 20000, "Công nợ khách")
        eq(snapshot["supplier_debt_remaining"], 20000, "Công nợ NCC")

        # 100k đầu ca + 100k bán tiền mặt + 20k trả trước + 20k thu nợ
        # - 40k hoàn tiền - 20k trả NCC = 180k.
        summary = shift_report_summary(session)
        eq(summary["expected_cash"], 180000, "Tiền dự kiến cuối ca")
        closed = close_session(session["id"], 180000, "Khớp Module 83")
        eq(closed["difference"], 0, "Chênh lệch chốt ca")

        with get_connection() as conn:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not conn.execute("PRAGMA foreign_key_check").fetchall()

        print("=== FINANCIAL RECONCILIATION TEST PASS ===")
        print("Stock 104 | Net revenue 120000 | Net profit 60000 | Expected cash 180000")
        return 0
    except Exception as exc:
        print("=== FINANCIAL RECONCILIATION TEST FAILED ===")
        print(f"{type(exc).__name__}: {exc}")
        print(traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
