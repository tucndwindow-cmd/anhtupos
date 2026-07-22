from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
page=(ROOT/'ui/pages/sales_page.py').read_text(encoding='utf-8')
service=(ROOT/'services/sales_service.py').read_text(encoding='utf-8')
for token in ['Thanh toán đa phương thức','scan_barcode_auto','quick_add_customer','F5','payment_splits','add_scanned_product']:
    assert token in page, token
for token in ['sale_payment_splits','save_payment_splits','invoice_payment_splits','debt_amount']:
    assert token in service, token
print('=== POS PRO ENTERPRISE MODULE118 CHECK PASS ===')
