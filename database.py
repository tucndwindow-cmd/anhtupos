import sqlite3
import os

from datetime import datetime
from core.search_utils import normalize_search_text


# =========================
# DATABASE
# =========================

from core.data_layout import normalize_legacy_data_layout
from core.paths import (
    APP_DATA_DIR,
    DATA_DIR,
    DB_PATH as APP_DB_PATH,
    ensure_app_dirs,
    migrate_database_to_appdata,
)

ensure_app_dirs()
normalize_legacy_data_layout()
migrate_database_to_appdata()

APP_DIR = str(APP_DATA_DIR)
DB_PATH = str(APP_DB_PATH)


# =========================
# CONNECT
# =========================

def get_connection():
    """Mở SQLite theo cấu hình ổn định cho ứng dụng POS một máy.

    timeout/busy_timeout giúp tránh lỗi "database is locked" khi backup,
    refresh hoặc thao tác gần nhau. foreign_keys bật kiểm tra quan hệ nếu
    schema có khai báo khóa ngoại.
    """
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.create_function("normalize_vi", 1, normalize_search_text, deterministic=True)
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA foreign_keys = ON")
    # Module 143: WAL + FULL synchronous ưu tiên độ bền dữ liệu khi mất điện.
    # journal_mode được SQLite duy trì trên file DB; gọi lại là an toàn.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    conn.execute("PRAGMA wal_autocheckpoint = 500")
    # Module 144: tối ưu cache cho ứng dụng desktop một máy, không đổi dữ liệu.
    conn.execute("PRAGMA temp_store = MEMORY")
    conn.execute("PRAGMA cache_size = -32768")  # khoảng 32 MB
    try:
        conn.execute("PRAGMA mmap_size = 268435456")  # tối đa 256 MB nếu hệ thống hỗ trợ
    except sqlite3.DatabaseError:
        pass
    return conn


# =========================
# VIETNAM TIME
# =========================

def get_vietnam_time():

    return datetime.now()


def _log_activity(action, detail=""):
    """Ghi nhật ký thao tác nhưng không làm hỏng giao dịch chính nếu log lỗi."""
    try:
        from services.activity_service import log_activity
        log_activity(action, detail)
    except Exception:
        pass


def _as_float(value, default=0.0):
    try:
        return float(value or 0)
    except Exception:
        return default


def _require_positive(value, field_name):
    number = _as_float(value)
    if number <= 0:
        raise ValueError(f"{field_name} phải lớn hơn 0.")
    return number


# =========================
# INIT DATABASE
# =========================

def init_db():

    conn = get_connection()

    c = conn.cursor()

    # PRODUCTS

    c.execute("""
        CREATE TABLE IF NOT EXISTS products (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,
            sku TEXT,

            category TEXT DEFAULT 'Khác',

            cost_price REAL DEFAULT 0,
            selling_price REAL DEFAULT 0,

            stock INTEGER DEFAULT 0,

            min_stock INTEGER DEFAULT 5,

            barcode TEXT,

            unit TEXT DEFAULT 'cái',

            image_url TEXT,

            unit2_name TEXT DEFAULT '',
            unit2_qty REAL DEFAULT 0,
            unit2_price REAL DEFAULT 0,

            unit3_name TEXT DEFAULT '',
            unit3_qty REAL DEFAULT 0,
            unit3_price REAL DEFAULT 0,

            is_active INTEGER DEFAULT 1,

            created_at TEXT

        )
    """)

    # ADD COLUMNS IF OLD DB

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN barcode TEXT
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN min_stock INTEGER DEFAULT 5
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN image_url TEXT
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN is_active INTEGER DEFAULT 1
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit2_name TEXT DEFAULT ''
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit2_qty REAL DEFAULT 0
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit2_price REAL DEFAULT 0
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit3_name TEXT DEFAULT ''
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit3_qty REAL DEFAULT 0
        """)
    except:
        pass

    try:
        c.execute("""
            ALTER TABLE products
            ADD COLUMN unit3_price REAL DEFAULT 0
        """)
    except:
        pass

# USERS

    c.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'staff'
    )
    """)

    c.execute("""
    INSERT OR IGNORE INTO users(
        username,
        password,
        role
    )
    VALUES(
        'admin',
        'admin123',
        'admin'
    )
    """)


# CUSTOMERS

    c.execute("""
        CREATE TABLE IF NOT EXISTS customers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            phone TEXT UNIQUE,
            points INTEGER DEFAULT 0,
            total_spent REAL DEFAULT 0,
            last_purchase TEXT
        )
    """)


    
# SUPPLIERS

    c.execute("""
        CREATE TABLE IF NOT EXISTS suppliers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            note TEXT,
            created_at TEXT
        )
    """)



# PURCHASE ORDERS

    c.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_number TEXT,
            supplier_id INTEGER,
            supplier_name TEXT,
            total_amount REAL DEFAULT 0,
            created_at TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS purchase_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_id INTEGER,
            product_id INTEGER,
            product_name TEXT,
            quantity REAL,
            cost_price REAL,
            subtotal REAL
        )
    """)


# SALES

    c.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT,
            total_amount REAL DEFAULT 0,
            total_cost REAL DEFAULT 0,
            profit REAL DEFAULT 0,
            payment_method TEXT,
            customer_name TEXT,
            note TEXT,
            status TEXT DEFAULT 'completed',
            created_at TEXT
        )
    """)

    # Payment detail columns added in Module 32. Safe for old databases.
    for column_sql in [
        "ALTER TABLE sales ADD COLUMN original_amount REAL DEFAULT 0",
        "ALTER TABLE sales ADD COLUMN discount_amount REAL DEFAULT 0",
        "ALTER TABLE sales ADD COLUMN paid_amount REAL DEFAULT 0",
        "ALTER TABLE sales ADD COLUMN change_amount REAL DEFAULT 0",
    ]:
        try:
            c.execute(column_sql)
        except Exception:
            pass

    # SALE ITEMS

    c.execute("""
        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER,
            product_id INTEGER,
            product_name TEXT,
            sku TEXT,
            quantity REAL,
            sale_unit TEXT,
            stock_ratio REAL DEFAULT 1,
            unit_price REAL,
            cost_price REAL,
            subtotal REAL
        )
    """)

    try:
        c.execute("ALTER TABLE sale_items ADD COLUMN sale_unit TEXT")
    except:
        pass

    try:
        c.execute("ALTER TABLE sale_items ADD COLUMN stock_ratio REAL DEFAULT 1")
    except:
        pass

    conn.commit()

    conn.close()


# =========================
# PRODUCTS
# =========================

def get_products(search="", limit=100, offset=0):
    """Tìm sản phẩm có phân trang, ưu tiên đường dẫn index nhanh.

    Module 144 dùng các cột search_* đã chuẩn hóa để tránh gọi normalize_vi trên
    toàn bộ bảng cho mỗi lần gõ. Nếu DB cũ chưa migration, tự fallback an toàn.
    """
    conn = get_connection()
    try:
        keyword = str(search or "").strip()
        safe_limit = max(1, min(int(limit), 500))
        safe_offset = max(0, int(offset))
        if not keyword:
            rows = conn.execute(
                "SELECT * FROM products ORDER BY name COLLATE NOCASE LIMIT ? OFFSET ?",
                (safe_limit, safe_offset),
            ).fetchall()
            return [dict(row) for row in rows]

        normalized = normalize_search_text(keyword)
        contains = f"%{normalized}%"
        prefix = f"{normalized}%"
        try:
            rows = conn.execute(
                """
                SELECT p.*
                FROM products p
                WHERE p.search_name LIKE ?
                   OR p.search_sku LIKE ?
                   OR p.search_barcode LIKE ?
                   OR EXISTS(
                       SELECT 1 FROM product_barcodes pb
                       WHERE pb.product_id=p.id AND pb.barcode LIKE ?
                   )
                ORDER BY
                    CASE
                        WHEN p.search_sku=? OR p.search_barcode=? THEN 0
                        WHEN EXISTS(SELECT 1 FROM product_barcodes pb WHERE pb.product_id=p.id AND pb.barcode=?) THEN 0
                        WHEN p.search_sku LIKE ? OR p.search_barcode LIKE ? THEN 1
                        WHEN p.search_name LIKE ? THEN 2
                        ELSE 3
                    END,
                    p.name COLLATE NOCASE
                LIMIT ? OFFSET ?
                """,
                (contains, contains, contains, f"%{keyword}%",
                 normalized, normalized, keyword,
                 prefix, prefix, prefix, safe_limit, safe_offset),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = conn.execute(
                """
                SELECT p.* FROM products p
                WHERE normalize_vi(COALESCE(p.name,'')) LIKE ?
                   OR normalize_vi(COALESCE(p.sku,'')) LIKE ?
                   OR normalize_vi(COALESCE(p.barcode,'')) LIKE ?
                   OR EXISTS(
                       SELECT 1 FROM product_barcodes pb
                       WHERE pb.product_id=p.id
                         AND normalize_vi(COALESCE(pb.barcode,'')) LIKE ?
                   )
                ORDER BY
                    CASE
                        WHEN normalize_vi(COALESCE(p.sku,''))=? THEN 0
                        WHEN normalize_vi(COALESCE(p.barcode,''))=? THEN 0
                        WHEN EXISTS(SELECT 1 FROM product_barcodes pb WHERE pb.product_id=p.id AND normalize_vi(COALESCE(pb.barcode,''))=?) THEN 0
                        WHEN normalize_vi(COALESCE(p.sku,'')) LIKE ? THEN 1
                        WHEN normalize_vi(COALESCE(p.barcode,'')) LIKE ? THEN 1
                        WHEN normalize_vi(COALESCE(p.name,'')) LIKE ? THEN 2
                        ELSE 3
                    END,
                    p.name COLLATE NOCASE LIMIT ? OFFSET ?
                """,
                (contains, contains, contains, contains,
                 normalized, normalized, normalized,
                 prefix, prefix, prefix, safe_limit, safe_offset),
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def count_products(search=""):
    conn = get_connection()
    try:
        if search:
            like = f"%{normalize_search_text(search)}%"
            try:
                row = conn.execute(
                    """SELECT COUNT(*) AS total FROM products
                       WHERE search_name LIKE ? OR search_sku LIKE ? OR search_barcode LIKE ?""",
                    (like, like, like),
                ).fetchone()
            except sqlite3.OperationalError:
                row = conn.execute(
                    """SELECT COUNT(*) AS total FROM products
                       WHERE normalize_vi(COALESCE(name,'')) LIKE ?
                          OR normalize_vi(COALESCE(sku,'')) LIKE ?
                          OR normalize_vi(COALESCE(barcode,'')) LIKE ?""",
                    (like, like, like),
                ).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS total FROM products").fetchone()
        return int(row["total"] or 0)
    finally:
        conn.close()


def get_product_summary(search=""):
    conn = get_connection()
    try:
        params = ()
        where = ""
        if search:
            like = f"%{normalize_search_text(search)}%"
            try:
                conn.execute("SELECT search_name FROM products LIMIT 0")
                where = "WHERE search_name LIKE ? OR search_sku LIKE ? OR search_barcode LIKE ?"
            except sqlite3.OperationalError:
                where = "WHERE normalize_vi(COALESCE(name,'')) LIKE ? OR normalize_vi(COALESCE(sku,'')) LIKE ? OR normalize_vi(COALESCE(barcode,'')) LIKE ?"
            params = (like, like, like)
        row = conn.execute(
            f"""SELECT COUNT(*) AS total,
                       COALESCE(SUM(CASE WHEN stock <= COALESCE(min_stock,5) THEN 1 ELSE 0 END),0) AS low_stock,
                       COALESCE(SUM(COALESCE(stock,0) * COALESCE(cost_price,0)),0) AS inventory_value
                FROM products {where}""",
            params,
        ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "low_stock": int(row["low_stock"] or 0),
            "inventory_value": float(row["inventory_value"] or 0),
        }
    finally:
        conn.close()

def add_product(data):

    conn=get_connection()

    c=conn.cursor()

    created_at=get_vietnam_time().strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    payload = dict(data)
    payload["search_name"] = normalize_search_text(payload.get("name", ""))
    payload["search_sku"] = normalize_search_text(payload.get("sku", ""))
    payload["search_barcode"] = normalize_search_text(payload.get("barcode", ""))

    c.execute("""

    INSERT INTO products(

    name,
    sku,
    category,
    cost_price,
    selling_price,
    stock,
    min_stock,
    barcode,
    unit,

    unit2_name,
    unit2_qty,
    unit2_price,

    unit3_name,
    unit3_qty,
    unit3_price,

    image_url,
    is_active,
    search_name,
    search_sku,
    search_barcode,
    created_at

    )

    VALUES(

    :name,
    :sku,
    :category,
    :cost_price,
    :selling_price,
    :stock,
    :min_stock,
    :barcode,
    :unit,

    :unit2_name,
    :unit2_qty,
    :unit2_price,

    :unit3_name,
    :unit3_qty,
    :unit3_price,

    :image_url,
    :is_active,
    :search_name,
    :search_sku,
    :search_barcode,
    :created_at

    )

    """,

    {
        **payload,
        "created_at":created_at
    })

    conn.commit()

    conn.close()

def update_product(product_id,data):

    conn=get_connection()

    c=conn.cursor()
    payload = dict(data)
    payload["search_name"] = normalize_search_text(payload.get("name", ""))
    payload["search_sku"] = normalize_search_text(payload.get("sku", ""))
    payload["search_barcode"] = normalize_search_text(payload.get("barcode", ""))

    c.execute("""

    UPDATE products

    SET

    name=:name,
    sku=:sku,
    category=:category,
    cost_price=:cost_price,
    selling_price=:selling_price,
    stock=:stock,
    min_stock=:min_stock,
    barcode=:barcode,
    unit=:unit,

    unit2_name=:unit2_name,
    unit2_qty=:unit2_qty,
    unit2_price=:unit2_price,

    unit3_name=:unit3_name,
    unit3_qty=:unit3_qty,
    unit3_price=:unit3_price,

    image_url=:image_url,
    is_active=:is_active,
    search_name=:search_name,
    search_sku=:search_sku,
    search_barcode=:search_barcode

    WHERE id=:id

    """,

    {
        **payload,
        "id":product_id
    })

    conn.commit()

    conn.close()

def delete_product(product_id):

    conn=get_connection()

    c=conn.cursor()

    c.execute(
        "DELETE FROM products WHERE id=?",
        (product_id,)
    )

    conn.commit()

    conn.close()

def update_stock(product_id, new_stock	):

    conn = get_connection()

    c = conn.cursor()

    c.execute("""
        UPDATE products
        SET stock=?
        WHERE id=?
    """,
    (
        new_stock,
        product_id
    ))

    conn.commit()

    conn.close()


# =========================
# SALES
# =========================

def generate_invoice_number():

    now = get_vietnam_time()

    return f"HD{now.strftime('%Y%m%d%H%M%S')}"


def create_sale(
    items,
    total_amount,
    total_cost=None,
    payment_method="cash",
    customer_name="",
    note="",
    original_amount=None,
    discount_amount=0,
    paid_amount=0,
    change_amount=0,
    conn=None,
):
    """Tạo hóa đơn bán hàng bằng một giao dịch an toàn.

    Module 25 kiểm tra đủ tồn kho trước khi ghi hóa đơn, tính giá vốn theo
    đơn vị quy đổi và rollback toàn bộ nếu có lỗi giữa chừng.
    """
    if not items:
        raise ValueError("Giỏ hàng trống, không thể tạo hóa đơn.")

    owns_connection = conn is None
    conn = conn or get_connection()
    c = conn.cursor()

    try:
        now = get_vietnam_time()
        created_at = now.strftime("%Y-%m-%d %H:%M:%S")
        invoice = generate_invoice_number()

        normalized_items = []
        calculated_total = 0.0
        calculated_cost = 0.0

        # Gom cùng sản phẩm để kiểm tra tồn kho đúng cả khi bán nhiều đơn vị khác nhau.
        required_by_product = {}

        for item in items:
            product_id = int(item["product_id"])
            quantity = _require_positive(item.get("quantity"), "Số lượng bán")
            unit_price = _as_float(item.get("unit_price"))
            if unit_price < 0:
                raise ValueError("Đơn giá bán không được âm.")

            stock_ratio = _as_float(item.get("stock_ratio", 1), 1)
            if stock_ratio <= 0:
                stock_ratio = 1
            real_qty = quantity * stock_ratio

            cost_price = _as_float(item.get("cost_price"))
            subtotal = _as_float(item.get("subtotal"), quantity * unit_price)
            if subtotal <= 0:
                subtotal = quantity * unit_price

            normalized = {
                "product_id": product_id,
                "product_name": item.get("product_name", ""),
                "sku": item.get("sku", ""),
                "quantity": quantity,
                "sale_unit": item.get("sale_unit", ""),
                "stock_ratio": stock_ratio,
                "real_qty": real_qty,
                "unit_price": unit_price,
                "cost_price": cost_price,
                "subtotal": subtotal,
            }
            normalized_items.append(normalized)
            calculated_total += subtotal
            calculated_cost += cost_price * real_qty
            required_by_product[product_id] = required_by_product.get(product_id, 0.0) + real_qty

        original_total = _as_float(original_amount, calculated_total)
        discount = max(0.0, _as_float(discount_amount, 0))
        final_total = _as_float(total_amount, max(0.0, original_total - discount))
        if final_total < 0:
            raise ValueError("Tổng tiền hóa đơn không được âm.")
        paid = max(0.0, _as_float(paid_amount, final_total))
        change = max(0.0, _as_float(change_amount, paid - final_total))

        # Kiểm tra sản phẩm tồn tại và đủ tồn kho trước khi ghi hóa đơn.
        for product_id, required_qty in required_by_product.items():
            c.execute("SELECT id, name, COALESCE(stock,0) AS stock FROM products WHERE id=?", (product_id,))
            product = c.fetchone()
            if not product:
                raise ValueError(f"Sản phẩm ID {product_id} không còn tồn tại.")
            current_stock = _as_float(product["stock"])
            if current_stock < required_qty:
                raise ValueError(
                    f"Không đủ tồn kho cho '{product['name']}'. "
                    f"Còn {current_stock:g}, cần {required_qty:g}."
                )

        profit = final_total - calculated_cost

        c.execute("""
            INSERT INTO sales (
                invoice_number,
                original_amount,
                discount_amount,
                total_amount,
                total_cost,
                profit,
                paid_amount,
                change_amount,
                payment_method,
                customer_name,
                note,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            invoice,
            original_total,
            discount,
            final_total,
            calculated_cost,
            profit,
            paid,
            change,
            payment_method,
            customer_name,
            note,
            "completed",
            created_at,
        ))

        sale_id = c.lastrowid

        for item in normalized_items:
            c.execute("""
                INSERT INTO sale_items (
                    sale_id,
                    product_id,
                    product_name,
                    sku,
                    quantity,
                    sale_unit,
                    stock_ratio,
                    unit_price,
                    cost_price,
                    subtotal
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sale_id,
                item["product_id"],
                item["product_name"],
                item.get("sku", ""),
                item["quantity"],
                item.get("sale_unit", ""),
                item.get("stock_ratio", 1),
                item["unit_price"],
                item["cost_price"],
                item["subtotal"],
            ))

            c.execute("""
                UPDATE products
                SET stock = stock - ?
                WHERE id = ?
            """, (item["real_qty"], item["product_id"]))

        if owns_connection:
            conn.commit()
            _log_activity("Tạo hóa đơn", f"{invoice} - {final_total:,.0f} đ - Lãi {profit:,.0f} đ")
        return invoice

    except Exception:
        if owns_connection:
            conn.rollback()
        raise
    finally:
        if owns_connection:
            conn.close()

def get_sales(limit=100, start_date=None, end_date=None):

    conn = get_connection()

    c = conn.cursor()

    sql = """
        SELECT *
        FROM sales
    """

    params = []

    where = []

    if start_date:
        where.append("date(created_at) >= date(?)")
        params.append(start_date)

    if end_date:
        where.append("date(created_at) <= date(?)")
        params.append(end_date)

    if where:
        sql += " WHERE " + " AND ".join(where)

    sql += """
        ORDER BY created_at DESC
        LIMIT ?
    """

    params.append(limit)

    c.execute(sql, tuple(params))

    rows = [
        dict(r)
        for r in c.fetchall()
    ]

    conn.close()

    return rows

def get_sale_items(sale_id):

    conn = get_connection()

    c = conn.cursor()

    c.execute("""
        SELECT *
        FROM sale_items
        WHERE sale_id=?
    """,
    (sale_id,))

    rows = [
        dict(r)
        for r in c.fetchall()
    ]

    conn.close()

    return rows

# =========================
# SEARCH INVOICE
# =========================

def search_invoices(keyword=""):

    conn = get_connection()

    c = conn.cursor()

    c.execute("""
        SELECT *
        FROM sales
        WHERE normalize_vi(COALESCE(invoice_number,'')) LIKE ?
        ORDER BY created_at DESC
    """,
    (
        f"%{normalize_search_text(keyword)}%",
    ))

    rows = [
        dict(r)
        for r in c.fetchall()
    ]

    conn.close()

    return rows

# =========================
# INVOICE ADVANCED
# =========================

def search_invoices_products(keyword=""):
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        SELECT DISTINCT s.*
        FROM sales s
        LEFT JOIN sale_items si ON s.id=si.sale_id
        WHERE normalize_vi(COALESCE(s.invoice_number,'')) LIKE ?
        OR normalize_vi(COALESCE(si.product_name,'')) LIKE ?
        ORDER BY s.created_at DESC
    """,(f"%{normalize_search_text(keyword)}%", f"%{normalize_search_text(keyword)}%"))

    rows=[dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def delete_invoices_by_date(start_date, end_date):
    """Xóa hóa đơn theo khoảng ngày và hoàn lại tồn kho đã bán.

    Trước Module 25 thao tác xóa hóa đơn chỉ xóa doanh thu nhưng không trả lại
    tồn, dễ làm sai số tồn kho. Hàm này gom sale_items, hoàn tồn rồi mới xóa.
    """
    conn = get_connection()
    c = conn.cursor()

    try:
        c.execute(
            "SELECT id, invoice_number FROM sales WHERE date(created_at) BETWEEN ? AND ?",
            (start_date, end_date),
        )
        sales = c.fetchall()
        sale_ids = [r["id"] for r in sales]

        if sale_ids:
            placeholders = ",".join("?" for _ in sale_ids)
            c.execute(f"""
                SELECT product_id, quantity, COALESCE(sale_unit,'') AS sale_unit,
                       COALESCE(stock_ratio,0) AS stock_ratio
                FROM sale_items
                WHERE sale_id IN ({placeholders})
            """, sale_ids)
            rows = c.fetchall()

            for row in rows:
                ratio = _as_float(row["stock_ratio"], 0)
                if ratio <= 0:
                    ratio = 1.0
                    # sale_items cũ chưa lưu stock_ratio nên suy ra từ tên đơn vị hiện tại nếu có.
                    c.execute("SELECT unit, unit2_name, unit2_qty, unit3_name, unit3_qty FROM products WHERE id=?", (row["product_id"],))
                    p = c.fetchone()
                    if p:
                        sale_unit = row["sale_unit"] or ""
                        if sale_unit and sale_unit == (p["unit2_name"] or ""):
                            ratio = _as_float(p["unit2_qty"], 1) or 1
                        elif sale_unit and sale_unit == (p["unit3_name"] or ""):
                            ratio = _as_float(p["unit3_qty"], 1) or 1
                restore_qty = _as_float(row["quantity"]) * ratio
                c.execute("UPDATE products SET stock = stock + ? WHERE id=?", (restore_qty, row["product_id"]))

            c.execute(f"DELETE FROM sale_items WHERE sale_id IN ({placeholders})", sale_ids)
            c.execute(f"DELETE FROM sales WHERE id IN ({placeholders})", sale_ids)

        conn.commit()
        _log_activity("Xóa hóa đơn", f"Từ {start_date} đến {end_date} - {len(sale_ids)} hóa đơn")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_invoices_by_period(period):
    conn=get_connection()
    c=conn.cursor()

    queries={
    "today":"date(created_at)=date('now','localtime')",
    "yesterday":"date(created_at)=date('now','-1 day','localtime')",
    "week":"date(created_at)>=date('now','-7 day','localtime')",
    "month":"strftime('%Y-%m',created_at)=strftime('%Y-%m','now','localtime')"
    }

    c.execute(
    f"SELECT * FROM sales WHERE {queries[period]} ORDER BY created_at DESC"
    )

    rows=[dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# =========================
# DASHBOARD STATS
# =========================

def dashboard_stats(period="today"):
    conn=get_connection()
    c=conn.cursor()

    queries={
        "today":"date(created_at)=date('now','localtime')",
        "yesterday":"date(created_at)=date('now','-1 day','localtime')",
        "month":"strftime('%Y-%m',created_at)=strftime('%Y-%m','now','localtime')",
        "year":"strftime('%Y',created_at)=strftime('%Y','now','localtime')"
    }

    c.execute(f"""
        SELECT
        COALESCE(SUM(total_amount),0),
        COALESCE(SUM(profit),0)
        FROM sales
        WHERE {queries[period]}
    """)

    revenue,profit=c.fetchone()

    c.execute(f"""
        SELECT product_name,SUM(quantity) qty
        FROM sale_items si
        JOIN sales s ON s.id=si.sale_id
        WHERE {queries[period]}
        GROUP BY product_name
        ORDER BY qty DESC
        LIMIT 3
    """)

    top=c.fetchall()
    conn.close()
    return revenue,profit,top

# =========================
# WEEKLY REVENUE
# =========================


def get_weekly_revenue():

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
    SELECT
    strftime('%w',created_at) day,
    COALESCE(SUM(total_amount),0)
    FROM sales
    WHERE date(created_at)>=date(
        'now',
        '-6 day',
        'localtime'
    )
    GROUP BY day
    """)

    data=c.fetchall()
    conn.close()

    days_map={
        "1":"T2",
        "2":"T3",
        "3":"T4",
        "4":"T5",
        "5":"T6",
        "6":"T7",
        "0":"CN"
    }

    result={
        "T2":0,
        "T3":0,
        "T4":0,
        "T5":0,
        "T6":0,
        "T7":0,
        "CN":0
    }

    for row in data:

        day=days_map.get(str(row[0]))

        if day:
            result[day]=row[1]

    return result


# =========================
# SETTINGS
# =========================

def init_settings():
    conn=get_connection()
    c=conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS settings(
        id INTEGER PRIMARY KEY,
        store_name TEXT DEFAULT 'AN TU POS',
        address TEXT,
        phone TEXT,
        receipt_footer TEXT DEFAULT 'Cam on quy khach',
        app_password TEXT DEFAULT '',
        auto_backup TEXT DEFAULT 'True',
        backup_time TEXT DEFAULT '3h',
        receipt_paper_size TEXT DEFAULT '80mm',
        receipt_printer_name TEXT DEFAULT '',
        receipt_logo_path TEXT DEFAULT '',
        receipt_qr_data TEXT DEFAULT '',
        receipt_qr_caption TEXT DEFAULT 'Quét mã để chuyển khoản',
        first_run_completed INTEGER NOT NULL DEFAULT 1
    )
    """)

    for sql in [
        "ALTER TABLE settings ADD COLUMN app_password TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN auto_backup TEXT DEFAULT 'True'",
        "ALTER TABLE settings ADD COLUMN backup_time TEXT DEFAULT '3h'",
        "ALTER TABLE settings ADD COLUMN receipt_paper_size TEXT DEFAULT '80mm'",
        "ALTER TABLE settings ADD COLUMN receipt_printer_name TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN receipt_logo_path TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN receipt_qr_data TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN receipt_qr_caption TEXT DEFAULT 'Quét mã để chuyển khoản'",
        "ALTER TABLE settings ADD COLUMN first_run_completed INTEGER NOT NULL DEFAULT 1"
    ]:
        try:c.execute(sql)
        except:pass

    c.execute("INSERT OR IGNORE INTO settings(id) VALUES(1)")
    conn.commit()
    conn.close()

def get_settings():
    conn=get_connection()
    c=conn.cursor()
    c.execute("SELECT * FROM settings WHERE id=1")
    r=c.fetchone()
    conn.close()
    return dict(r) if r else {}

def save_settings(data):
    old=get_settings()
    merged={**old,**data}

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
    UPDATE settings SET
    store_name=?,
    address=?,
    phone=?,
    receipt_footer=?,
    app_password=?,
    auto_backup=?,
    backup_time=?,
    receipt_paper_size=?,
    receipt_printer_name=?,
    receipt_logo_path=?,
    receipt_qr_data=?,
    receipt_qr_caption=?,
    first_run_completed=?
    WHERE id=1
    """,(
        merged.get("store_name",""),
        merged.get("address",""),
        merged.get("phone",""),
        merged.get("receipt_footer",""),
        merged.get("app_password",""),
        merged.get("auto_backup","True"),
        merged.get("backup_time","3h"),
        merged.get("receipt_paper_size","80mm"),
        merged.get("receipt_printer_name",""),
        merged.get("receipt_logo_path",""),
        merged.get("receipt_qr_data",""),
        merged.get("receipt_qr_caption","Quét mã để chuyển khoản"),
        int(merged.get("first_run_completed",1) or 0)
    ))
    conn.commit()
    conn.close()

def get_customers(search=""):
    conn=get_connection()
    c=conn.cursor()
    c.execute("SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY name",
              (f"%{search}%",f"%{search}%"))
    rows=[dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def add_customer(name,phone):
    conn=get_connection()
    c=conn.cursor()
    c.execute("INSERT INTO customers(name,phone) VALUES(?,?)",(name,phone))
    conn.commit()
    conn.close()


def update_customer_points(customer_id, amount):
    conn=get_connection()
    c=conn.cursor()

    points=int(amount/10000)
    now=get_vietnam_time().strftime('%Y-%m-%d %H:%M:%S')

    c.execute("""
    UPDATE customers
    SET points=points+?,
        total_spent=total_spent+?,
        last_purchase=?
    WHERE id=?
    """,(points,amount,now,customer_id))

    conn.commit()
    conn.close()


# =========================
# SUPPLIERS
# =========================

def get_suppliers(search=""):

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
        SELECT *
        FROM suppliers
        WHERE name LIKE ?
        OR phone LIKE ?
        ORDER BY name
    """,(f"%{search}%",f"%{search}%"))

    rows=[dict(r) for r in c.fetchall()]

    conn.close()

    return rows


def add_supplier(data):

    conn=get_connection()
    c=conn.cursor()

    created_at=get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")

    c.execute("""
        INSERT INTO suppliers(
            name,
            phone,
            address,
            note,
            created_at
        )
        VALUES(?,?,?,?,?)
    """,(
        data.get("name",""),
        data.get("phone",""),
        data.get("address",""),
        data.get("note",""),
        created_at
    ))

    conn.commit()
    conn.close()


def update_supplier(supplier_id,data):

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
        UPDATE suppliers
        SET
        name=?,
        phone=?,
        address=?,
        note=?
        WHERE id=?
    """,(
        data.get("name",""),
        data.get("phone",""),
        data.get("address",""),
        data.get("note",""),
        supplier_id
    ))

    conn.commit()
    conn.close()


def delete_supplier(supplier_id):

    conn=get_connection()
    c=conn.cursor()

    c.execute(
        "DELETE FROM suppliers WHERE id=?",
        (supplier_id,)
    )

    conn.commit()
    conn.close()


# =========================
# PURCHASES
# =========================

def generate_purchase_number():
    now=get_vietnam_time()
    return f"PN{now.strftime('%Y%m%d%H%M%S')}"


def create_purchase(supplier_id, supplier_name, items):
    """Tạo phiếu nhập hàng bằng giao dịch an toàn."""
    if not items:
        raise ValueError("Phiếu nhập chưa có sản phẩm.")

    conn = get_connection()
    c = conn.cursor()

    try:
        purchase_number = generate_purchase_number()
        created_at = get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")

        normalized_items = []
        total_amount = 0.0
        for item in items:
            product_id = int(item["product_id"])
            quantity = _require_positive(item.get("quantity"), "Số lượng nhập")
            cost_price = _as_float(item.get("cost_price"))
            if cost_price < 0:
                raise ValueError("Giá nhập không được âm.")
            subtotal = quantity * cost_price
            c.execute("SELECT id, name FROM products WHERE id=?", (product_id,))
            product = c.fetchone()
            if not product:
                raise ValueError(f"Sản phẩm ID {product_id} không còn tồn tại.")
            normalized_items.append({
                "product_id": product_id,
                "product_name": item.get("product_name") or product["name"],
                "quantity": quantity,
                "cost_price": cost_price,
                "subtotal": subtotal,
            })
            total_amount += subtotal

        c.execute("""
            INSERT INTO purchase_orders(
                purchase_number,
                supplier_id,
                supplier_name,
                total_amount,
                created_at
            )
            VALUES(?,?,?,?,?)
        """, (
            purchase_number,
            supplier_id,
            supplier_name,
            total_amount,
            created_at,
        ))

        purchase_id = c.lastrowid

        for item in normalized_items:
            c.execute("""
                INSERT INTO purchase_items(
                    purchase_id,
                    product_id,
                    product_name,
                    quantity,
                    cost_price,
                    subtotal
                )
                VALUES(?,?,?,?,?,?)
            """, (
                purchase_id,
                item["product_id"],
                item["product_name"],
                item["quantity"],
                item["cost_price"],
                item["subtotal"],
            ))

            c.execute("""
                UPDATE products
                SET stock=stock+?,
                    cost_price=?
                WHERE id=?
            """, (
                item["quantity"],
                item["cost_price"],
                item["product_id"],
            ))

        conn.commit()
        _log_activity("Nhập hàng", f"{purchase_number} - {supplier_name} - {total_amount:,.0f} đ")
        return purchase_number
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# =========================
# PURCHASE HISTORY
# =========================

def get_purchases(limit=200):

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
        SELECT *
        FROM purchase_orders
        ORDER BY created_at DESC
        LIMIT ?
    """,(limit,))

    rows=[dict(r) for r in c.fetchall()]

    conn.close()

    return rows


def get_purchase_items(purchase_id):

    conn=get_connection()
    c=conn.cursor()

    c.execute("""
        SELECT *
        FROM purchase_items
        WHERE purchase_id=?
    """,(purchase_id,))

    rows=[dict(r) for r in c.fetchall()]

    conn.close()

    return rows


# =========================
# SALES RETURNS / REFUNDS
# =========================

def get_sale_return_summary(sale_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT sri.sale_item_id, COALESCE(SUM(sri.quantity),0) returned_qty
               FROM sales_return_items sri
               JOIN sales_returns sr ON sr.id=sri.return_id
               WHERE sr.sale_id=? GROUP BY sri.sale_item_id""", (sale_id,)
        ).fetchall()
        return {int(r["sale_item_id"]): float(r["returned_qty"] or 0) for r in rows}
    finally:
        conn.close()

def get_sale_returns(sale_id):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM sales_returns WHERE sale_id=? ORDER BY created_at DESC, id DESC", (sale_id,)
        ).fetchall()]
    finally:
        conn.close()

def create_sale_return(sale_id, return_items, refund_method="cash", note="", created_by=""):
    """Tạo phiếu trả hàng trong một transaction và hoàn tồn an toàn."""
    if not return_items:
        raise ValueError("Bạn chưa chọn sản phẩm cần trả.")
    conn = get_connection()
    try:
        sale = conn.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
        if not sale:
            raise ValueError("Hóa đơn không tồn tại.")
        if str(sale["status"] or "").lower() in ("cancelled", "deleted"):
            raise ValueError("Hóa đơn đã hủy, không thể trả hàng.")
        now = get_vietnam_time()
        return_number = f"TH{now.strftime('%Y%m%d%H%M%S%f')[:17]}"
        normalized=[]; total_refund=0.0
        for entry in return_items:
            sale_item_id=int(entry.get("sale_item_id") or 0)
            qty=_require_positive(entry.get("quantity"), "Số lượng trả")
            item=conn.execute("SELECT * FROM sale_items WHERE id=? AND sale_id=?", (sale_item_id, sale_id)).fetchone()
            if not item:
                raise ValueError("Dòng sản phẩm không thuộc hóa đơn này.")
            already=conn.execute(
                """SELECT COALESCE(SUM(sri.quantity),0) FROM sales_return_items sri
                   JOIN sales_returns sr ON sr.id=sri.return_id
                   WHERE sri.sale_item_id=? AND sr.sale_id=?""", (sale_item_id, sale_id)
            ).fetchone()[0]
            remaining=float(item["quantity"] or 0)-float(already or 0)
            if qty > remaining + 1e-9:
                raise ValueError(f"'{item['product_name']}' chỉ còn có thể trả {remaining:g}.")
            ratio=float(item["stock_ratio"] or 1) if "stock_ratio" in item.keys() else 1.0
            if ratio <= 0: ratio=1.0
            unit_price=float(item["unit_price"] or 0)
            refund=round(qty*unit_price, 2)
            normalized.append((item, qty, ratio, unit_price, refund))
            total_refund += refund
        conn.execute(
            """INSERT INTO sales_returns(return_number,sale_id,invoice_number,refund_amount,refund_method,note,created_by,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (return_number, sale_id, sale["invoice_number"], total_refund, refund_method, note.strip(), created_by, now.strftime("%Y-%m-%d %H:%M:%S"))
        )
        return_id=conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for item,qty,ratio,unit_price,refund in normalized:
            conn.execute(
                """INSERT INTO sales_return_items(return_id,sale_item_id,product_id,product_name,quantity,stock_ratio,unit_price,refund_amount)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (return_id,item["id"],item["product_id"],item["product_name"],qty,ratio,unit_price,refund)
            )
            conn.execute("UPDATE products SET stock=stock+? WHERE id=?", (qty*ratio,item["product_id"]))
        new_returned=float(sale["returned_amount"] or 0)+total_refund if "returned_amount" in sale.keys() else total_refund
        total_qty=conn.execute("SELECT COALESCE(SUM(quantity),0) FROM sale_items WHERE sale_id=?",(sale_id,)).fetchone()[0]
        returned_qty=conn.execute(
            """SELECT COALESCE(SUM(sri.quantity),0) FROM sales_return_items sri JOIN sales_returns sr ON sr.id=sri.return_id WHERE sr.sale_id=?""",(sale_id,)
        ).fetchone()[0]
        status="returned" if float(returned_qty or 0) >= float(total_qty or 0)-1e-9 else "partially_returned"
        conn.execute("UPDATE sales SET returned_amount=?, status=? WHERE id=?", (new_returned,status,sale_id))
        # Module 74: hoàn tiền được ghi tự động vào Sổ quỹ, cùng transaction với phiếu trả hàng.
        if total_refund > 0 and str(refund_method or "").lower() not in ("none", "no_refund"):
            try:
                from services.cashbook_service import create_transaction
                create_transaction(
                    "payment", total_refund, "Hoàn tiền trả hàng",
                    f"Hoàn tiền hóa đơn {sale['invoice_number']}",
                    "bank" if str(refund_method).lower() in ("transfer", "bank") else "cash",
                    "sales_return", return_id, return_number, note, conn=conn,
                )
            except Exception:
                raise
        conn.commit()
        _log_activity("Trả hàng", f"{return_number} - {sale['invoice_number']} - {total_refund:,.0f} đ")
        return return_number, total_refund
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()
