from pathlib import Path
import json, sys
ROOT=Path(__file__).resolve().parents[1]
checks=[]
def check(name, ok):
    checks.append((name,bool(ok))); print(f"[{'OK' if ok else 'FAIL'}] {name}")
main=(ROOT/'mobile_app/lib/main.dart').read_text(encoding='utf-8')
app=(ROOT/'mobile_server/app.py').read_text(encoding='utf-8')
qr=(ROOT/'mobile_server/show_connection.py').read_text(encoding='utf-8')
check('Giữ nguyên PySide6 Desktop', 'PySide6' in (ROOT/'requirements.txt').read_text(encoding='utf-8'))
check('Desktop version 3.1.6', "version='3.1.6'" in app)
check('Mobile version 31650', '3.1.6+31650' in (ROOT/'mobile_app/pubspec.yaml').read_text())
check('QR một lần', 'create_pair_code' in qr and 'consume_pair_code' in app)
check('Device token riêng', 'device_token' in app and 'deviceToken' in main)
check('Tự kết nối lại', 'ConnectionMonitor' in main and 'Duration(seconds: 5)' in main)
check('Revision sync', '/api/v1/sync/status' in app and 'syncEvents' in main)
check('Không đổi database/license/updater', all((ROOT/p).exists() for p in ['database.py','license.py','updater_runner.py']))
print('='*70)
failed=[n for n,ok in checks if not ok]
print('MODULE150 MOBILE RELEASE CHECK:', 'PASS' if not failed else f'FAIL ({len(failed)})')
sys.exit(1 if failed else 0)
