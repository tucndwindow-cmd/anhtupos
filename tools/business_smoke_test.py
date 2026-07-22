from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="antu_pos_business_test_"))

from core.migrations import run_migrations
from services.auth_service import login
from database import add_product, get_products, create_sale
from services.customer_service import create_customer, list_customers
from services.supplier_service import create_supplier, list_suppliers
from services.purchase_service import make_purchase
from services.debt_service import create_debt, list_debts, record_payment
from services.cash_session_service import open_session, active_session, attach_sale_to_active_session, close_session, shift_report_summary
from services.report_service import best_selling_rows, revenue_report_rows, low_stock_rows


def _product_payload(name: str, sku: str, cost: float, price: float, stock: float, min_stock: float = 2):
    return {
        "name": name,
        "sku": sku,
        "category": "Test",
        "cost_price": cost,
        "selling_price": price,
        "stock": stock,
        "min_stock": min_stock,
        "barcode": "",
        "unit": "cái",
        "unit2_name": "",
        "unit2_qty": 0,
        "unit2_price": 0,
        "unit3_name": "",
        "unit3_qty": 0,
        "unit3_price": 0,
        "image_url": "",
        "is_active": 1,
    }


def main() -> int:
    try:
        run_migrations(create_backup=False)
        assert login("admin", "admin123"), "Không đăng nhập được admin mặc định"

        # Sản phẩm + tồn kho
        add_product(_product_payload("SP Test 52", "SP52", 10000, 20000, 10, 3))
        product = [p for p in get_products("SP52", 999) if p["sku"] == "SP52"][0]
        assert product["stock"] == 10

        # Khách hàng
        create_customer("Khách Test 52", "0900000052")
        customer = [c for c in list_customers("0900000052") if c["phone"] == "0900000052"][0]

        # Mở ca + bán hàng
        open_session(100000, "test module 52")
        session = active_session()
        assert session and session["status"] == "open"

        cart = [{
            "product_id": product["id"],
            "product_name": product["name"],
            "name": product["name"],
            "sku": product["sku"],
            "quantity": 2,
            "sale_unit": "cái",
            "unit": "cái",
            "stock_ratio": 1,
            "unit_price": 20000,
            "price": 20000,
            "cost_price": 10000,
            "subtotal": 40000,
        }]
        invoice_no = create_sale(cart, 40000, 20000, payment_method="cash", customer_name=customer["name"])
        attach_sale_to_active_session(invoice_no)

        # Kiểm tra tồn sau bán
        product_after = [p for p in get_products("SP52", 999) if p["sku"] == "SP52"][0]
        assert product_after["stock"] == 8, f"Tồn sau bán sai: {product_after['stock']}"

        # Nhà cung cấp + nhập hàng
        create_supplier("NCC Test 52", "0910000052", "Hà Nội", "test")
        supplier = [s for s in list_suppliers("0910000052") if s["phone"] == "0910000052"][0]
        make_purchase(
            supplier,
            [{
                "product_id": product["id"],
                "product_name": product["name"],
                "name": product["name"],
                "sku": product["sku"],
                "quantity": 5,
                "cost_price": 9000,
                "subtotal": 45000,
            }],
        )
        product_after_purchase = [p for p in get_products("SP52", 999) if p["sku"] == "SP52"][0]
        assert product_after_purchase["stock"] == 13, f"Tồn sau nhập sai: {product_after_purchase['stock']}"

        # Công nợ
        create_debt("customer", customer["id"], customer["name"], "HD52", 100000, 20000, "test nợ")
        debt = [d for d in list_debts("customer", "HD52") if d["reference_no"] == "HD52"][0]
        assert debt["remaining_amount"] == 80000
        record_payment("customer", debt["id"], 30000, "cash", "trả test")
        debt2 = [d for d in list_debts("customer", "HD52") if d["reference_no"] == "HD52"][0]
        assert debt2["remaining_amount"] == 50000

        # Báo cáo
        assert best_selling_rows("", ""), "Báo cáo bán chạy không có dữ liệu"
        assert revenue_report_rows("", ""), "Báo cáo doanh thu không có dữ liệu"
        assert isinstance(low_stock_rows(), list)

        # Đóng ca theo đúng công thức hiện hành: đầu ca + bán tiền mặt + thu quỹ - chi quỹ.
        expected = shift_report_summary(session)["expected_cash"]
        closed = close_session(session["id"], expected, "đóng test")
        assert closed["status"] == "closed"
        assert abs(float(closed["difference"] or 0)) < 0.01

        print("=== BUSINESS SMOKE TEST PASS ===")
        return 0
    except Exception as exc:
        print("=== BUSINESS SMOKE TEST FAILED ===")
        print(f"{type(exc).__name__}: {exc}")
        print(traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
