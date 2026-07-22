from __future__ import annotations

import ast
import sqlite3
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SERVICES = ROOT / "services"
FORBIDDEN = ("CREATE TABLE", "CREATE INDEX", "ALTER TABLE", "DROP TABLE", "DROP INDEX")


def check_no_service_ddl() -> None:
    violations = []
    for path in SERVICES.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                upper = node.value.upper()
                if any(token in upper for token in FORBIDDEN):
                    violations.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    if violations:
        raise AssertionError("DDL còn nằm trong service: " + ", ".join(violations))


def check_migrations_on_legacy_schema() -> None:
    # Kiểm tra trực tiếp các migration mới trên schema cũ tối thiểu.
    from core import migrations

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "legacy.db"
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        conn.executescript(
            """
            CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, sku TEXT, barcode TEXT, is_active INTEGER, stock REAL, min_stock REAL, category TEXT);
            CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE suppliers(id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE sales(id INTEGER PRIMARY KEY, invoice_number TEXT, total_amount REAL, created_at TEXT, status TEXT, cashier_username TEXT);
            CREATE TABLE sale_items(id INTEGER PRIMARY KEY, sale_id INTEGER, product_id INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT);
            CREATE TABLE supplier_debts(id INTEGER PRIMARY KEY, remaining_amount REAL);
            CREATE TABLE inventory_movements(id INTEGER PRIMARY KEY, product_id INTEGER, created_at TEXT);
            INSERT INTO customers(id,name) VALUES(1,'Khách cũ');
            INSERT INTO suppliers(id,name) VALUES(1,'Nhà cung cấp cũ');
            """
        )
        for func in (
            migrations.migration_014_sales_payment_splits,
            migrations.migration_015_customer_crm_schema,
            migrations.migration_016_supplier_pro_schema,
            migrations.migration_017_inventory_barcode_pro,
            migrations.migration_018_auth_security_columns,
            migrations.migration_019_hkd_accounting_schema,
        ):
            func(conn)
        conn.commit()

        required_tables = {
            "sale_payment_splits",
            "customer_point_transactions",
            "product_barcodes",
            "hkd_accounting_profile",
            "hkd_accounting_adjustments",
            "hkd_accounting_period_locks",
        }
        actual = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = required_tables - actual
        if missing:
            raise AssertionError(f"Thiếu bảng sau migration: {sorted(missing)}")

        customer = conn.execute("SELECT customer_code FROM customers WHERE id=1").fetchone()[0]
        supplier = conn.execute("SELECT supplier_code FROM suppliers WHERE id=1").fetchone()[0]
        if customer != "KH000001" or supplier != "NCC00001":
            raise AssertionError("Backfill mã khách hàng/nhà cung cấp không đúng")

        user_cols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
        movement_cols = {r[1] for r in conn.execute("PRAGMA table_info(inventory_movements)")}
        if "must_change_password" not in user_cols or "movement_group" not in movement_cols:
            raise AssertionError("Thiếu cột bảo mật hoặc nhóm biến động kho")
        conn.close()


if __name__ == "__main__":
    check_no_service_ddl()
    check_migrations_on_legacy_schema()
    print("=== SCHEMA CONSOLIDATION CHECK PASS ===")
