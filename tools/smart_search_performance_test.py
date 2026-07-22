from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database
from core.search_utils import normalize_search_text


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="antu-smart-search-") as tmp:
        db_path = Path(tmp) / "search.db"
        database.DB_PATH = str(db_path)
        conn = database.get_connection()
        conn.executescript(
            """
            CREATE TABLE products(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT, sku TEXT, barcode TEXT, stock REAL DEFAULT 0,
                min_stock REAL DEFAULT 5, cost_price REAL DEFAULT 0,
                is_active INTEGER DEFAULT 1
            );
            CREATE TABLE product_barcodes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER, barcode TEXT, label TEXT DEFAULT '',
                unit_name TEXT DEFAULT '', unit_ratio REAL DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        rows=[]
        for i in range(12000):
            name = f"San pham thu nghiem {i:05d}"
            if i == 4321:
                name = "Sữa chua nếp cẩm Đà Lạt"
            rows.append((name, f"SKU{i:05d}", f"893{i:09d}", 20, 5, 10000, 1))
        conn.executemany(
            "INSERT INTO products(name,sku,barcode,stock,min_stock,cost_price,is_active) VALUES(?,?,?,?,?,?,?)",
            rows,
        )
        product_id = conn.execute("SELECT id FROM products WHERE sku='SKU04321'").fetchone()[0]
        conn.execute("INSERT INTO product_barcodes(product_id,barcode) VALUES(?,?)", (product_id, "ALT-4321"))
        conn.commit(); conn.close()

        assert normalize_search_text("Đồ Ăn  VẶT") == "do an vat"
        started=time.perf_counter(); result=database.get_products("sua chua nep cam da lat", limit=20); elapsed=time.perf_counter()-started
        assert result and result[0]["sku"] == "SKU04321", result[:2]
        result=database.get_products("SKU04321", limit=20)
        assert result and result[0]["sku"] == "SKU04321"
        result=database.get_products("ALT-4321", limit=20)
        assert result and result[0]["sku"] == "SKU04321"
        if elapsed > 1.5:
            raise AssertionError(f"Tìm không dấu quá chậm: {elapsed:.3f}s")
        print(f"SMART_SEARCH_PASS rows=12000 accentless={elapsed:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
