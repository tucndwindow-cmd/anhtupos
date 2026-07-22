from __future__ import annotations
import os, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
os.environ['LOCALAPPDATA']=tempfile.mkdtemp(prefix='antu_pos_m76_')
from core.migrations import run_migrations
from services.auth_service import login, CurrentUser, set_current_user, ROLE_SALES, ROLE_WAREHOUSE, has_permission
from services.activity_service import log_activity, read_audit_logs

def main():
    run_migrations(create_backup=False)
    assert login('admin','admin123')
    assert has_permission('adjust_stock') and has_permission('clear_activity')
    log_activity('Kiểm thử audit','ABC123','security','test','123',{'x':1},{'x':2})
    row=read_audit_logs(10,'ABC123')[0]
    assert row['username']=='admin' and row['category']=='security' and row['entity_id']=='123'
    set_current_user(CurrentUser(2,'sale-test',ROLE_SALES))
    assert has_permission('create_sale') and has_permission('collect_customer_debt')
    assert not has_permission('adjust_stock') and not has_permission('return_invoice')
    set_current_user(CurrentUser(3,'kho-test',ROLE_WAREHOUSE))
    assert has_permission('create_purchase') and not has_permission('delete_purchase')
    print('=== PERMISSIONS & AUDIT SMOKE TEST PASS ===')
    return 0
if __name__=='__main__': raise SystemExit(main())
