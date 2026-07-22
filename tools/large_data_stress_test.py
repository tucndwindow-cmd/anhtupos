from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Bắt buộc dùng vùng dữ liệu tạm, tuyệt đối không chạm database thật.
os.environ['LOCALAPPDATA'] = tempfile.mkdtemp(prefix='antu_pos_large_data_')

from core.migrations import run_migrations
from database import get_connection, get_products, count_products, get_product_summary

PRODUCTS = int(os.environ.get('ANTU_STRESS_PRODUCTS', '10000'))
SALES = int(os.environ.get('ANTU_STRESS_SALES', '20000'))
ITEMS_PER_SALE = 3


def timed(label, func, limit_seconds):
    started = time.perf_counter()
    value = func()
    elapsed = time.perf_counter() - started
    print(f'[TIME] {label}: {elapsed:.3f}s (giới hạn {limit_seconds:.1f}s)')
    if elapsed > limit_seconds:
        raise AssertionError(f'{label} quá chậm: {elapsed:.3f}s > {limit_seconds:.1f}s')
    return value


def seed_large_database():
    conn = get_connection()
    try:
        conn.execute('PRAGMA synchronous = OFF')
        conn.execute('PRAGMA journal_mode = MEMORY')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        products = [(
            f'Sản phẩm tải lớn {i:05d}', f'LOAD{i:05d}', 'Kiểm thử',
            1000 + (i % 500), 1800 + (i % 900), i % 250, 5,
            f'893{i:010d}', 'cái', '', 0, 0, '', 0, 0, '', 1, now,
        ) for i in range(PRODUCTS)]
        conn.executemany('''
            INSERT INTO products(name,sku,category,cost_price,selling_price,stock,min_stock,
                barcode,unit,unit2_name,unit2_qty,unit2_price,unit3_name,unit3_qty,unit3_price,
                image_url,is_active,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', products)

        base = datetime.now() - timedelta(days=365)
        sales = []
        for i in range(SALES):
            created = (base + timedelta(minutes=i * 20)).strftime('%Y-%m-%d %H:%M:%S')
            total = 6000 + (i % 1000)
            sales.append((
                f'HDLOAD{i:08d}', total, total * 0.58, 'cash' if i % 3 else 'transfer',
                f'Khách tải lớn {i % 500:04d}', '', 'completed', total, 0, total, 0,
                'stress', None, 0, created,
            ))
        conn.executemany('''
            INSERT INTO sales(invoice_number,total_amount,total_cost,payment_method,customer_name,
                note,status,original_amount,discount_amount,paid_amount,change_amount,
                cashier_username,cash_session_id,returned_amount,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', sales)

        sale_ids = [r[0] for r in conn.execute("SELECT id FROM sales WHERE invoice_number LIKE 'HDLOAD%' ORDER BY id").fetchall()]
        items = []
        for idx, sale_id in enumerate(sale_ids):
            for j in range(ITEMS_PER_SALE):
                product_id = ((idx * ITEMS_PER_SALE + j) % PRODUCTS) + 1
                items.append((sale_id, product_id, f'Sản phẩm tải lớn {product_id-1:05d}', 1, 2000, 2000, 1200, 'cái', 1))
        conn.executemany('''
            INSERT INTO sale_items(sale_id,product_id,product_name,quantity,unit_price,subtotal,cost_price,sale_unit,stock_ratio)
            VALUES(?,?,?,?,?,?,?,?,?)
        ''', items)
        conn.commit()
    finally:
        conn.close()


def main():
    try:
        print(f'=== LARGE DATA STRESS TEST: {PRODUCTS:,} sản phẩm / {SALES:,} hóa đơn / {SALES*ITEMS_PER_SALE:,} dòng hàng ===')
        run_migrations(create_backup=False)
        timed('Tạo dữ liệu kiểm thử', seed_large_database, 18.0)

        assert timed('Đếm toàn bộ sản phẩm', lambda: count_products(''), 1.0) == PRODUCTS
        page_offset = max(0, min(4900, PRODUCTS - 100))
        page = timed('Mở trang sản phẩm sâu', lambda: get_products('', limit=100, offset=page_offset), 1.0)
        assert len(page) == min(100, PRODUCTS)
        target_sku = f'LOAD{PRODUCTS - 1:05d}'
        exact = timed('Tra cứu SKU chính xác', lambda: get_products(target_sku, limit=20, offset=0), 1.0)
        assert any(x['sku'] == target_sku for x in exact)
        summary = timed('Tổng hợp tồn kho toàn bộ', lambda: get_product_summary(''), 1.5)
        assert summary['total'] == PRODUCTS and summary['inventory_value'] > 0

        conn = get_connection()
        try:
            recent = timed('Lấy 100 hóa đơn gần nhất', lambda: conn.execute(
                'SELECT id,invoice_number,total_amount,created_at FROM sales ORDER BY created_at DESC,id DESC LIMIT 100'
            ).fetchall(), 1.0)
            assert len(recent) == 100
            report = timed('Tổng hợp doanh thu 365 ngày', lambda: conn.execute('''
                SELECT substr(created_at,1,10) day, COUNT(*) invoice_count,
                       COALESCE(SUM(total_amount),0) revenue, COALESCE(SUM(total_cost),0) cost
                FROM sales WHERE created_at >= datetime('now','-366 day')
                GROUP BY substr(created_at,1,10) ORDER BY day
            ''').fetchall(), 2.0)
            assert report
            integrity = timed('PRAGMA integrity_check', lambda: conn.execute('PRAGMA integrity_check').fetchone()[0], 3.0)
            assert str(integrity).lower() == 'ok'
            fk = conn.execute('PRAGMA foreign_key_check').fetchall()
            assert not fk, f'Có {len(fk)} lỗi foreign key'
        finally:
            conn.close()

        print('=== LARGE DATA STRESS TEST PASS ===')
        return 0
    except Exception as exc:
        print('=== LARGE DATA STRESS TEST FAILED ===')
        print(f'{type(exc).__name__}: {exc}')
        print(traceback.format_exc())
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
