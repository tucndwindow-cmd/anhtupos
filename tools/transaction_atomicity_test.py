from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="antu_pos_atomicity_")

from core.migrations import run_migrations
from database import add_product, get_connection, get_products
from services.auth_service import login
import services.sales_service as sales_service


def product_payload():
    return {
        "name": "Sản phẩm kiểm thử rollback", "sku": "ROLLBACK130", "category": "Test",
        "cost_price": 10000, "selling_price": 20000, "stock": 10,
        "min_stock": 1, "barcode": "", "unit": "cái",
        "unit2_name": "", "unit2_qty": 0, "unit2_price": 0,
        "unit3_name": "", "unit3_qty": 0, "unit3_price": 0,
        "image_url": "", "is_active": 1,
    }


def cart(product):
    return [{
        "product_id": product["id"], "product_name": product["name"], "name": product["name"],
        "sku": product["sku"], "quantity": 2, "sale_unit": "cái", "unit": "cái",
        "stock_ratio": 1, "unit_price": 20000, "price": 20000,
        "cost_price": 10000, "subtotal": 40000,
    }]


def main() -> int:
    try:
        run_migrations(create_backup=False)
        assert login("admin", "admin123")
        add_product(product_payload())
        product = next(p for p in get_products("ROLLBACK130", 20) if p["sku"] == "ROLLBACK130")
        initial_stock = float(product["stock"])

        original = sales_service._insert_payment_splits
        def forced_failure(*args, **kwargs):
            raise RuntimeError("FAULT_INJECTION_AFTER_SALE_CREATE")
        sales_service._insert_payment_splits = forced_failure
        try:
            try:
                sales_service.create_invoice(cart(product), 40000, 20000, "cash", paid_amount=40000)
                raise AssertionError("Giao dịch lỗi nhưng không phát sinh exception")
            except RuntimeError as exc:
                assert "FAULT_INJECTION" in str(exc)
        finally:
            sales_service._insert_payment_splits = original

        with get_connection() as conn:
            sale_count = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
            item_count = conn.execute("SELECT COUNT(*) FROM sale_items").fetchone()[0]
            split_count = conn.execute("SELECT COUNT(*) FROM sale_payment_splits").fetchone()[0]
            stock = float(conn.execute("SELECT stock FROM products WHERE id=?", (product["id"],)).fetchone()[0])
            assert sale_count == 0, f"Còn {sale_count} hóa đơn sau rollback"
            assert item_count == 0, f"Còn {item_count} dòng hàng sau rollback"
            assert split_count == 0, f"Còn {split_count} thanh toán sau rollback"
            assert stock == initial_stock, f"Tồn kho {stock} != {initial_stock}"
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

        invoice_no, _ = sales_service.create_invoice(cart(product), 40000, 20000, "cash", paid_amount=40000)
        with get_connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM sales WHERE invoice_number=?", (invoice_no,)).fetchone()[0] == 1
            assert float(conn.execute("SELECT stock FROM products WHERE id=?", (product["id"],)).fetchone()[0]) == initial_stock - 2

        print("=== TRANSACTION ATOMICITY TEST PASS ===")
        print("Rollback hóa đơn, dòng hàng, thanh toán và tồn kho: OK")
        return 0
    except Exception as exc:
        print("=== TRANSACTION ATOMICITY TEST FAILED ===")
        print(f"{type(exc).__name__}: {exc}")
        print(traceback.format_exc())
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
