from __future__ import annotations
import os, sys, tempfile, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
os.environ['LOCALAPPDATA']=tempfile.mkdtemp(prefix='antu_pos_perf_test_')
from core.migrations import run_migrations
from database import add_product, get_products, count_products, get_product_summary, get_connection

def payload(i):
    return {'name':f'Sản phẩm hiệu năng {i:04d}','sku':f'PERF{i:04d}','category':'Test','cost_price':1000+i,'selling_price':2000+i,'stock':i%12,'min_stock':3,'barcode':f'893{i:010d}','unit':'cái','unit2_name':'','unit2_qty':0,'unit2_price':0,'unit3_name':'','unit3_qty':0,'unit3_price':0,'image_url':'','is_active':1}

def main():
    try:
        run_migrations(create_backup=False)
        for i in range(235): add_product(payload(i))
        assert count_products('PERF')==235
        p1=get_products('PERF',limit=100,offset=0)
        p3=get_products('PERF',limit=100,offset=200)
        assert len(p1)==100 and len(p3)==35
        assert set(x['id'] for x in p1).isdisjoint(x['id'] for x in p3)
        summary=get_product_summary('PERF')
        assert summary['total']==235 and summary['inventory_value']>0
        conn=get_connection()
        try:
            names={r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
        finally: conn.close()
        required={'idx_products_name','idx_products_sku','idx_products_barcode','idx_sales_created_at'}
        assert required.issubset(names), required-names
        print('=== PERFORMANCE & PAGING SMOKE TEST PASS ===')
        return 0
    except Exception as exc:
        print('=== PERFORMANCE & PAGING SMOKE TEST FAILED ===')
        print(f'{type(exc).__name__}: {exc}')
        print(traceback.format_exc())
        return 1
if __name__=='__main__': raise SystemExit(main())
