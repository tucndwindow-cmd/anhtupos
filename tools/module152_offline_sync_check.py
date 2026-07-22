from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
checks=[]
def check(name, ok):
    checks.append((name,bool(ok)))
    print(('[OK] ' if ok else '[FAIL] ')+name)
main=(root/'mobile_app/lib/main.dart').read_text(encoding='utf-8')
app=(root/'mobile_server/app.py').read_text(encoding='utf-8')
pub=(root/'mobile_app/pubspec.yaml').read_text(encoding='utf-8')
check('Desktop giữ nguyên PySide6', 'PySide6' in (root/'requirements.txt').read_text(encoding='utf-8'))
check('Desktop version 3.1.6', '3.1.6' in (root/'version.json').read_text(encoding='utf-8'))
check('Android build 31652', '3.1.6+31652' in pub)
check('Có bộ nhớ đệm ngoại tuyến', 'class OfflineStore' in main)
check('Có hàng đợi đơn ngoại tuyến', 'enqueueCheckout' in main and 'pendingCheckouts' in main)
check('Tự gửi lại khi có kết nối', 'offlineStore.flush(api)' in main)
check('Cache sản phẩm', 'saveProducts' in main and 'loadProducts' in main)
check('Cache hóa đơn', 'saveInvoices' in main and 'loadInvoices' in main)
check('Cache dashboard', 'saveDashboard' in main and 'loadDashboard' in main)
check('Chống hóa đơn trùng', 'client_request_id' in main and '_IDEMPOTENCY_FILE' in app)
check('QR và reconnect còn nguyên', '/api/v1/pair' in app and '/api/v1/sync/status' in app)
check('GitHub Actions còn nguyên', (root/'.github/workflows/build_android_apk.yml').exists())
check('Codemagic còn nguyên', (root/'codemagic.yaml').exists())
check('Dart braces cân bằng', main.count('{')==main.count('}'))
print('\nMODULE152 OFFLINE SYNC CHECK:', 'PASS' if all(v for _,v in checks) else 'FAIL')
sys.exit(0 if all(v for _,v in checks) else 1)
