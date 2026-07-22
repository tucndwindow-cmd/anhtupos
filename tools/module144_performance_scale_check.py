from __future__ import annotations

import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database
from core.migrations import migration_023_normalized_product_search


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="antu-module144-") as tmp:
        db = Path(tmp) / "perf.db"
        database.DB_PATH = str(db)
        conn = database.get_connection()
        conn.executescript(
            """
            CREATE TABLE products(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT, sku TEXT, barcode TEXT, category TEXT DEFAULT 'Khác',
                cost_price REAL DEFAULT 0, selling_price REAL DEFAULT 0,
                stock REAL DEFAULT 0, min_stock REAL DEFAULT 5,
                is_active INTEGER DEFAULT 1
            );
            CREATE TABLE product_barcodes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER, barcode TEXT
            );
            CREATE TABLE sales(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT, status TEXT, total_amount REAL
            );
            CREATE TABLE customers(id INTEGER PRIMARY KEY, customer_code TEXT);
            CREATE TABLE suppliers(id INTEGER PRIMARY KEY, supplier_code TEXT);
            """
        )
        batch=[]
        for i in range(50000):
            name=f"Sản phẩm thử nghiệm {i:05d}"
            if i == 43210:
                name="Sữa chua nếp cẩm Đà Lạt đặc biệt"
            batch.append((name, f"SKU{i:05d}", f"893{i:010d}", 20, 5, 10000, 15000, 1))
        conn.executemany(
            "INSERT INTO products(name,sku,barcode,stock,min_stock,cost_price,selling_price,is_active) VALUES(?,?,?,?,?,?,?,?)",
            batch,
        )
        conn.commit()
        migration_023_normalized_product_search(conn)
        conn.commit()
        indexes={r[1] for r in conn.execute("PRAGMA index_list(products)").fetchall()}
        required={"idx_products_search_name","idx_products_search_sku","idx_products_search_barcode"}
        assert required.issubset(indexes), (required, indexes)
        conn.close()

        started=time.perf_counter()
        rows=database.get_products("sua chua nep cam da lat", limit=20)
        elapsed=time.perf_counter()-started
        assert rows and rows[0]["sku"] == "SKU43210", rows[:2]
        assert elapsed < 1.2, f"Tìm 50.000 sản phẩm quá chậm: {elapsed:.3f}s"

        started=time.perf_counter()
        rows=database.get_products("SKU43210", limit=20)
        exact_elapsed=time.perf_counter()-started
        assert rows and rows[0]["sku"] == "SKU43210"
        assert exact_elapsed < 0.5, f"Tìm SKU quá chậm: {exact_elapsed:.3f}s"

        assert database.count_products() == 50000
        assert database.count_products("nep cam") == 1
        print(f"MODULE144_PERFORMANCE_PASS rows=50000 text={elapsed:.4f}s exact={exact_elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
