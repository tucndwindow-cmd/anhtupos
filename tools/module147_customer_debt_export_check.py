from __future__ import annotations
import json, py_compile, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
errors=[]
def check(label, cond):
    print(('[OK] ' if cond else '[FAIL] ')+label)
    if not cond: errors.append(label)
info=json.loads((ROOT/'version.json').read_text(encoding='utf-8'))
check('Version 3.1.6', info.get('version')=='3.1.6')
check('Module147 metadata', info.get('module')=='Module147')
service=(ROOT/'services/debt_service.py').read_text(encoding='utf-8')
page=(ROOT/'ui/pages/debts_page.py').read_text(encoding='utf-8')
for token in ['customer_debt_detail_report','export_customer_debt_detail_xlsx','period_debit','period_credit','sale_items']:
    check('Debt export service: '+token, token in service)
for token in ['Xuất công nợ chi tiết','ExportCustomerDebtDialog','QDateEdit','QFileDialog']:
    check('Debt export UI: '+token, token in page)
check('openpyxl dependency', 'openpyxl' in (ROOT/'requirements.txt').read_text(encoding='utf-8').lower())
for rel in ['services/debt_service.py','ui/pages/debts_page.py']:
    try: py_compile.compile(str(ROOT/rel),doraise=True); check('Compile '+rel,True)
    except Exception as e: check('Compile '+rel+': '+str(e),False)
if errors:
    print(f'MODULE147 CUSTOMER DEBT EXPORT: FAIL ({len(errors)} lỗi)'); sys.exit(1)
print('MODULE147 CUSTOMER DEBT EXPORT: PASS')
