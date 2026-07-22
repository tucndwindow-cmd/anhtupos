from __future__ import annotations

import sqlite3
from typing import Callable

from core.paths import safe_backup_database
from database import get_connection, init_db, init_settings
from core.search_utils import normalize_search_text


MIGRATION_TABLE = "schema_migrations"


def _ensure_migration_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {MIGRATION_TABLE}(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version INTEGER UNIQUE NOT NULL,
            name TEXT NOT NULL,
            applied_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def _applied_versions(conn: sqlite3.Connection) -> set[int]:
    _ensure_migration_table(conn)
    cur = conn.execute(f"SELECT version FROM {MIGRATION_TABLE}")
    return {int(row[0]) for row in cur.fetchall()}


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cur = conn.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cur.fetchall())


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    )
    return cur.fetchone() is not None


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    if _table_exists(conn, table) and not _column_exists(conn, table, column):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def migration_001_core_compatibility(conn: sqlite3.Connection) -> None:
    """Chuẩn hóa các cột V2 cần dùng, không xóa dữ liệu cũ."""

    # Products
    _add_column_if_missing(conn, "products", "barcode", "TEXT")
    _add_column_if_missing(conn, "products", "min_stock", "INTEGER DEFAULT 5")
    _add_column_if_missing(conn, "products", "image_url", "TEXT")
    _add_column_if_missing(conn, "products", "is_active", "INTEGER DEFAULT 1")
    _add_column_if_missing(conn, "products", "unit2_name", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "products", "unit2_qty", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "products", "unit2_price", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "products", "unit3_name", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "products", "unit3_qty", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "products", "unit3_price", "REAL DEFAULT 0")

    # Sales / sale_items
    _add_column_if_missing(conn, "sales", "payment_method", "TEXT DEFAULT 'cash'")
    _add_column_if_missing(conn, "sales", "customer_name", "TEXT DEFAULT 'Khách lẻ'")
    _add_column_if_missing(conn, "sales", "note", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "sales", "status", "TEXT DEFAULT 'completed'")
    _add_column_if_missing(conn, "sales", "original_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "discount_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "paid_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "change_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sale_items", "sale_unit", "TEXT DEFAULT ''")

    # Settings
    _add_column_if_missing(conn, "settings", "app_password", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "settings", "auto_backup", "TEXT DEFAULT 'True'")
    _add_column_if_missing(conn, "settings", "backup_time", "TEXT DEFAULT '3h'")


def migration_002_activity_log_table(conn: sqlite3.Connection) -> None:
    """Tạo bảng log nội bộ để các bản sau có thể ghi nhật ký vào DB nếu cần."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT,
            detail TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def migration_003_supplier_debt_base(conn: sqlite3.Connection) -> None:
    """Tạo nền tảng công nợ NCC cho module công nợ sau này."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS supplier_debts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER,
            supplier_name TEXT,
            purchase_number TEXT,
            total_amount REAL DEFAULT 0,
            paid_amount REAL DEFAULT 0,
            remaining_amount REAL DEFAULT 0,
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS supplier_debt_payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debt_id INTEGER,
            supplier_id INTEGER,
            amount REAL DEFAULT 0,
            payment_method TEXT DEFAULT 'cash',
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def migration_004_payment_details(conn: sqlite3.Connection) -> None:
    """Bổ sung thông tin thanh toán chi tiết cho hóa đơn bán hàng."""
    _add_column_if_missing(conn, "sales", "original_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "discount_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "paid_amount", "REAL DEFAULT 0")
    _add_column_if_missing(conn, "sales", "change_amount", "REAL DEFAULT 0")
    conn.execute("UPDATE sales SET original_amount = total_amount WHERE COALESCE(original_amount,0)=0")


def migration_005_customer_debt(conn: sqlite3.Connection) -> None:
    """Bổ sung công nợ khách hàng và lịch sử thu nợ."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_debts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            customer_name TEXT,
            invoice_number TEXT,
            total_amount REAL DEFAULT 0,
            paid_amount REAL DEFAULT 0,
            remaining_amount REAL DEFAULT 0,
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_debt_payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debt_id INTEGER,
            customer_id INTEGER,
            amount REAL DEFAULT 0,
            payment_method TEXT DEFAULT 'cash',
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def migration_006_staff_permissions(conn: sqlite3.Connection) -> None:
    """Chuẩn hóa tài khoản nhân viên cho phân quyền."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'sales'
        )
        """
    )
    # Không ghi đè tài khoản cũ. Auth service sẽ tự mã hóa mật khẩu cũ khi đăng nhập.
    conn.execute(
        "INSERT OR IGNORE INTO users(username,password,role) VALUES('admin','admin123','admin')"
    )


def migration_007_cash_sessions(conn: sqlite3.Connection) -> None:
    """Thêm chốt ca bán hàng và liên kết hóa đơn với ca."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cash_sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_number TEXT UNIQUE,
            user_id INTEGER,
            username TEXT,
            opening_cash REAL DEFAULT 0,
            closing_cash REAL DEFAULT 0,
            expected_cash REAL DEFAULT 0,
            cash_sales REAL DEFAULT 0,
            transfer_sales REAL DEFAULT 0,
            card_sales REAL DEFAULT 0,
            total_sales REAL DEFAULT 0,
            invoice_count INTEGER DEFAULT 0,
            difference REAL DEFAULT 0,
            note_open TEXT DEFAULT '',
            note_close TEXT DEFAULT '',
            status TEXT DEFAULT 'open',
            opened_at TEXT DEFAULT CURRENT_TIMESTAMP,
            closed_at TEXT
        )
        """
    )
    _add_column_if_missing(conn, "sales", "cashier_username", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "sales", "cash_session_id", "INTEGER")




def migration_008_sales_returns(conn: sqlite3.Connection) -> None:
    """Bổ sung trả hàng/hoàn tiền có lịch sử và chống trả vượt số lượng."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sales_returns(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            return_number TEXT UNIQUE NOT NULL,
            sale_id INTEGER NOT NULL,
            invoice_number TEXT NOT NULL,
            refund_amount REAL DEFAULT 0,
            refund_method TEXT DEFAULT 'cash',
            note TEXT DEFAULT '',
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sales_return_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            return_id INTEGER NOT NULL,
            sale_item_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT DEFAULT '',
            quantity REAL DEFAULT 0,
            stock_ratio REAL DEFAULT 1,
            unit_price REAL DEFAULT 0,
            refund_amount REAL DEFAULT 0
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_returns_sale_id ON sales_returns(sale_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_return_items_sale_item_id ON sales_return_items(sale_item_id)")
    _add_column_if_missing(conn, "sales", "returned_amount", "REAL DEFAULT 0")


def migration_009_inventory_control(conn: sqlite3.Connection) -> None:
    """Lưu lịch sử biến động kho và các phiên kiểm kê an toàn."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory_movements(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            product_name TEXT DEFAULT '',
            movement_type TEXT DEFAULT 'adjustment',
            reference_number TEXT DEFAULT '',
            quantity_before REAL DEFAULT 0,
            quantity_change REAL DEFAULT 0,
            quantity_after REAL DEFAULT 0,
            reason TEXT DEFAULT '',
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS stocktakes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stocktake_number TEXT UNIQUE NOT NULL,
            note TEXT DEFAULT '',
            total_items INTEGER DEFAULT 0,
            changed_items INTEGER DEFAULT 0,
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS stocktake_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stocktake_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT DEFAULT '',
            system_qty REAL DEFAULT 0,
            actual_qty REAL DEFAULT 0,
            difference_qty REAL DEFAULT 0,
            reason TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_inventory_movements_product ON inventory_movements(product_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_inventory_movements_created ON inventory_movements(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stocktake_items_stocktake ON stocktake_items(stocktake_id)")


def migration_010_cashbook(conn: sqlite3.Connection) -> None:
    """Sổ quỹ thu chi, liên kết công nợ/hoàn tiền và giữ lịch sử hủy."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cashbook_transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_number TEXT UNIQUE NOT NULL,
            transaction_type TEXT NOT NULL,
            amount REAL DEFAULT 0,
            category TEXT DEFAULT '',
            description TEXT DEFAULT '',
            payment_method TEXT DEFAULT 'cash',
            reference_type TEXT DEFAULT 'manual',
            reference_id INTEGER,
            reference_number TEXT DEFAULT '',
            cash_session_id INTEGER,
            created_by TEXT DEFAULT '',
            note TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            cancelled_at TEXT,
            cancelled_by TEXT DEFAULT '',
            cancel_reason TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cashbook_created ON cashbook_transactions(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cashbook_type ON cashbook_transactions(transaction_type)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cashbook_reference ON cashbook_transactions(reference_type, reference_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cashbook_session ON cashbook_transactions(cash_session_id)")


def migration_011_audit_permissions(conn: sqlite3.Connection) -> None:
    """Module 76: mở rộng nhật ký DB để truy vết người dùng và đối tượng thay đổi."""
    _add_column_if_missing(conn, "activity_logs", "user_id", "INTEGER DEFAULT 0")
    _add_column_if_missing(conn, "activity_logs", "username", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "role", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "category", "TEXT DEFAULT 'system'")
    _add_column_if_missing(conn, "activity_logs", "entity_type", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "entity_id", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "before_data", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "after_data", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "activity_logs", "success", "INTEGER DEFAULT 1")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_activity_user ON activity_logs(username)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_activity_category ON activity_logs(category)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_activity_entity ON activity_logs(entity_type, entity_id)")


def migration_012_large_data_performance(conn: sqlite3.Connection) -> None:
    """Module 77: chỉ thêm index an toàn để tăng tốc tra cứu và báo cáo dữ liệu lớn."""
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_products_name ON products(name)",
        "CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku)",
        "CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode)",
        "CREATE INDEX IF NOT EXISTS idx_products_active_name ON products(is_active, name)",
        "CREATE INDEX IF NOT EXISTS idx_sales_created_at ON sales(created_at)",
        "CREATE INDEX IF NOT EXISTS idx_sales_invoice_number ON sales(invoice_number)",
        "CREATE INDEX IF NOT EXISTS idx_sales_customer_name ON sales(customer_name)",
        "CREATE INDEX IF NOT EXISTS idx_sale_items_product_id ON sale_items(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_customer_debts_remaining ON customer_debts(remaining_amount)",
        "CREATE INDEX IF NOT EXISTS idx_supplier_debts_remaining ON supplier_debts(remaining_amount)",
        "CREATE INDEX IF NOT EXISTS idx_cash_sessions_username_status ON cash_sessions(username, status)",
    ]
    for sql in indexes:
        conn.execute(sql)


def migration_013_stress_test_indexes(conn: sqlite3.Connection) -> None:
    """Module 81: index bổ sung cho dữ liệu lớn; chỉ tạo mới, không sửa dữ liệu."""
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_products_active_stock ON products(is_active, stock, min_stock)",
        "CREATE INDEX IF NOT EXISTS idx_products_category_name ON products(category, name)",
        "CREATE INDEX IF NOT EXISTS idx_sales_status_created ON sales(status, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_sales_cashier_created ON sales(cashier_username, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_sale_items_sale_id ON sale_items(sale_id)",
        "CREATE INDEX IF NOT EXISTS idx_sale_items_sale_product ON sale_items(sale_id, product_id)",
        "CREATE INDEX IF NOT EXISTS idx_inventory_movements_product_created ON inventory_movements(product_id, created_at)",
    ]
    for sql in indexes:
        conn.execute(sql)


def migration_014_sales_payment_splits(conn: sqlite3.Connection) -> None:
    """Tập trung schema thanh toán nhiều phương thức vào migration."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sale_payment_splits(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            invoice_number TEXT DEFAULT '',
            payment_method TEXT NOT NULL,
            amount REAL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_sale_payment_splits_sale "
        "ON sale_payment_splits(sale_id)"
    )


def migration_015_customer_crm_schema(conn: sqlite3.Connection) -> None:
    """Tập trung schema CRM/điểm khách hàng và dữ liệu mặc định."""
    additions = {
        "customer_code": "TEXT DEFAULT ''",
        "email": "TEXT DEFAULT ''",
        "birthday": "TEXT DEFAULT ''",
        "address": "TEXT DEFAULT ''",
        "note": "TEXT DEFAULT ''",
        "member_tier": "TEXT DEFAULT 'Đồng'",
        "invoice_count": "INTEGER DEFAULT 0",
        "total_profit": "REAL DEFAULT 0",
        "created_at": "TEXT DEFAULT ''",
    }
    for name, definition in additions.items():
        _add_column_if_missing(conn, "customers", name, definition)
    _add_column_if_missing(conn, "sales", "customer_id", "INTEGER")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_point_transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            transaction_type TEXT DEFAULT 'earn',
            points REAL DEFAULT 0,
            amount_reference REAL DEFAULT 0,
            reference_type TEXT DEFAULT '',
            reference_id TEXT DEFAULT '',
            note TEXT DEFAULT '',
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_customer_point_customer "
        "ON customer_point_transactions(customer_id, created_at)"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_code "
        "ON customers(customer_code) WHERE customer_code<>''"
    )
    rows = conn.execute(
        "SELECT id, customer_code, created_at FROM customers ORDER BY id"
    ).fetchall()
    for row in rows:
        customer_id = int(row["id"] if hasattr(row, "keys") else row[0])
        code = str((row["customer_code"] if hasattr(row, "keys") else row[1]) or "").strip()
        created = str((row["created_at"] if hasattr(row, "keys") else row[2]) or "").strip()
        conn.execute(
            "UPDATE customers SET customer_code=?, created_at=COALESCE(NULLIF(created_at,''), CURRENT_TIMESTAMP) WHERE id=?",
            (code or f"KH{customer_id:06d}", customer_id),
        )


def migration_016_supplier_pro_schema(conn: sqlite3.Connection) -> None:
    """Tập trung schema nhà cung cấp nâng cao và hạn thanh toán."""
    additions = {
        "supplier_code": "TEXT DEFAULT ''",
        "email": "TEXT DEFAULT ''",
        "tax_code": "TEXT DEFAULT ''",
        "contact_person": "TEXT DEFAULT ''",
        "rating": "INTEGER DEFAULT 3",
        "payment_terms_days": "INTEGER DEFAULT 30",
        "purchase_count": "INTEGER DEFAULT 0",
        "total_purchase": "REAL DEFAULT 0",
        "last_purchase": "TEXT DEFAULT ''",
    }
    for name, definition in additions.items():
        _add_column_if_missing(conn, "suppliers", name, definition)
    _add_column_if_missing(conn, "supplier_debts", "due_date", "TEXT DEFAULT ''")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_supplier_code "
        "ON suppliers(supplier_code) WHERE supplier_code<>''"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_supplier_debt_due "
        "ON supplier_debts(due_date, remaining_amount)"
    )
    rows = conn.execute("SELECT id, supplier_code FROM suppliers ORDER BY id").fetchall()
    for row in rows:
        supplier_id = int(row["id"] if hasattr(row, "keys") else row[0])
        code = str((row["supplier_code"] if hasattr(row, "keys") else row[1]) or "").strip()
        if not code:
            conn.execute(
                "UPDATE suppliers SET supplier_code=? WHERE id=?",
                (f"NCC{supplier_id:05d}", supplier_id),
            )


def migration_017_inventory_barcode_pro(conn: sqlite3.Connection) -> None:
    """Tập trung schema nhiều mã vạch và nhóm biến động kho."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS product_barcodes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            barcode TEXT NOT NULL UNIQUE,
            label TEXT DEFAULT '',
            unit_name TEXT DEFAULT '',
            unit_ratio REAL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_product_barcodes_product "
        "ON product_barcodes(product_id)"
    )
    _add_column_if_missing(conn, "inventory_movements", "movement_group", "TEXT DEFAULT ''")


def migration_018_auth_security_columns(conn: sqlite3.Connection) -> None:
    """Đưa cột bảo mật tài khoản về migration tập trung."""
    _add_column_if_missing(conn, "users", "must_change_password", "INTEGER DEFAULT 0")


def migration_019_hkd_accounting_schema(conn: sqlite3.Connection) -> None:
    """Tập trung toàn bộ schema sổ HKD vào migration."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS hkd_accounting_profile(
            id INTEGER PRIMARY KEY CHECK(id=1),
            business_name TEXT DEFAULT '',
            address TEXT DEFAULT '',
            tax_code TEXT DEFAULT '',
            representative TEXT DEFAULT '',
            currency TEXT DEFAULT 'VND',
            book_type TEXT DEFAULT 'S2a-HKD',
            industry_group TEXT DEFAULT 'Phân phối, cung cấp hàng hóa',
            vat_rate REAL DEFAULT 1,
            pit_rate REAL DEFAULT 0.5,
            preparer_name TEXT DEFAULT '',
            owner_name TEXT DEFAULT '',
            signing_place TEXT DEFAULT '',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    for column_name in ("preparer_name", "owner_name", "signing_place"):
        _add_column_if_missing(conn, "hkd_accounting_profile", column_name, "TEXT DEFAULT ''")
    conn.execute(
        """
        INSERT OR IGNORE INTO hkd_accounting_profile(
            id, business_name, address, tax_code, representative, currency,
            book_type, industry_group, vat_rate, pit_rate, preparer_name,
            owner_name, signing_place
        ) VALUES(1,'','','','','VND','S2a-HKD',
                 'Phân phối, cung cấp hàng hóa',1,0.5,'','','')
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS hkd_accounting_adjustments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_date TEXT NOT NULL,
            document_no TEXT DEFAULT '',
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            industry_group TEXT DEFAULT '',
            note TEXT DEFAULT '',
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS hkd_accounting_period_locks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_type TEXT NOT NULL,
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            locked_by TEXT DEFAULT '',
            locked_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(book_type, period_start, period_end)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_hkd_adjustments_date "
        "ON hkd_accounting_adjustments(book_date)"
    )


def migration_020_undo_actions(conn: sqlite3.Connection) -> None:
    """Lưu tác vụ có thể hoàn tác mà không sửa lịch sử nghiệp vụ gốc."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS undo_actions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT DEFAULT '',
            description TEXT DEFAULT '',
            payload_json TEXT NOT NULL,
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT DEFAULT '',
            undone INTEGER DEFAULT 0,
            undone_by TEXT DEFAULT '',
            undone_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_undo_available "
        "ON undo_actions(undone, created_at)"
    )


def migration_021_smart_search_indexes(conn: sqlite3.Connection) -> None:
    """Index cho mã tra cứu chính xác và các danh sách thường dùng."""
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers(phone)",
        "CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name)",
        "CREATE INDEX IF NOT EXISTS idx_suppliers_phone ON suppliers(phone)",
        "CREATE INDEX IF NOT EXISTS idx_suppliers_name ON suppliers(name)",
        "CREATE INDEX IF NOT EXISTS idx_product_barcodes_barcode_product ON product_barcodes(barcode, product_id)",
        "CREATE INDEX IF NOT EXISTS idx_sale_items_product_name ON sale_items(product_name)",
    ]
    for sql in indexes:
        conn.execute(sql)



def migration_022_first_run_setup(conn: sqlite3.Connection) -> None:
    """Đánh dấu database đang nâng cấp là đã thiết lập.

    Database mẫu đi kèm bộ cài sẽ được đặt lại về 0 trong bước đóng gói,
    còn database của người dùng cũ không bị hiện wizard lần nữa.
    """
    _add_column_if_missing(conn, "settings", "first_run_completed", "INTEGER NOT NULL DEFAULT 1")
    conn.execute("UPDATE settings SET first_run_completed=1 WHERE first_run_completed IS NULL")


def migration_023_normalized_product_search(conn: sqlite3.Connection) -> None:
    """Module 144: cột tìm kiếm chuẩn hóa và index cho dữ liệu sản phẩm lớn."""
    _add_column_if_missing(conn, "products", "search_name", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "products", "search_sku", "TEXT DEFAULT ''")
    _add_column_if_missing(conn, "products", "search_barcode", "TEXT DEFAULT ''")

    rows = conn.execute("SELECT id, name, sku, barcode FROM products").fetchall()
    conn.executemany(
        "UPDATE products SET search_name=?, search_sku=?, search_barcode=? WHERE id=?",
        [(
            normalize_search_text(row[1] or ""),
            normalize_search_text(row[2] or ""),
            normalize_search_text(row[3] or ""),
            int(row[0]),
        ) for row in rows],
    )
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_products_search_name ON products(search_name)",
        "CREATE INDEX IF NOT EXISTS idx_products_search_sku ON products(search_sku)",
        "CREATE INDEX IF NOT EXISTS idx_products_search_barcode ON products(search_barcode)",
        "CREATE INDEX IF NOT EXISTS idx_products_active_search_name ON products(is_active, search_name)",
        "CREATE INDEX IF NOT EXISTS idx_sales_created_status_total ON sales(created_at, status, total_amount)",
        "CREATE INDEX IF NOT EXISTS idx_customers_code ON customers(customer_code)",
        "CREATE INDEX IF NOT EXISTS idx_suppliers_code ON suppliers(supplier_code)",
    ]
    for sql in indexes:
        conn.execute(sql)


MIGRATIONS: list[tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "core_compatibility", migration_001_core_compatibility),
    (2, "activity_log_table", migration_002_activity_log_table),
    (3, "supplier_debt_base", migration_003_supplier_debt_base),
    (4, "payment_details", migration_004_payment_details),
    (5, "customer_debt", migration_005_customer_debt),
    (6, "staff_permissions", migration_006_staff_permissions),
    (7, "cash_sessions", migration_007_cash_sessions),
    (8, "sales_returns", migration_008_sales_returns),
    (9, "inventory_control", migration_009_inventory_control),
    (10, "cashbook", migration_010_cashbook),
    (11, "audit_permissions", migration_011_audit_permissions),
    (12, "large_data_performance", migration_012_large_data_performance),
    (13, "stress_test_indexes", migration_013_stress_test_indexes),
    (14, "sales_payment_splits", migration_014_sales_payment_splits),
    (15, "customer_crm_schema", migration_015_customer_crm_schema),
    (16, "supplier_pro_schema", migration_016_supplier_pro_schema),
    (17, "inventory_barcode_pro", migration_017_inventory_barcode_pro),
    (18, "auth_security_columns", migration_018_auth_security_columns),
    (19, "hkd_accounting_schema", migration_019_hkd_accounting_schema),
    (20, "undo_actions", migration_020_undo_actions),
    (21, "smart_search_indexes", migration_021_smart_search_indexes),
    (22, "first_run_setup", migration_022_first_run_setup),
    (23, "normalized_product_search", migration_023_normalized_product_search),
]


def run_migrations(create_backup: bool = True) -> list[str]:
    """
    Chạy migration an toàn.

    - Không xóa dữ liệu cũ.
    - Chỉ tạo bảng/cột còn thiếu.
    - Ghi lại version đã chạy để lần sau không chạy lại.
    - Tạo backup trước khi cập nhật schema.
    """

    # Đảm bảo DB và bảng cơ bản tồn tại trước khi migration.
    init_db()
    init_settings()

    conn = get_connection()
    applied_names: list[str] = []
    try:
        _ensure_migration_table(conn)
        applied = _applied_versions(conn)
        pending = [m for m in MIGRATIONS if m[0] not in applied]

        if pending and create_backup:
            safe_backup_database("before_migration")

        for version, name, func in pending:
            func(conn)
            conn.execute(
                f"INSERT OR IGNORE INTO {MIGRATION_TABLE}(version, name) VALUES(?, ?)",
                (version, name),
            )
            applied_names.append(f"{version:03d}_{name}")

        conn.commit()
        return applied_names
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
