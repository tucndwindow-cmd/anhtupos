from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=(ROOT/'services'/'bi_service.py').read_text(encoding='utf-8')
p=(ROOT/'ui'/'pages'/'bi_page.py').read_text(encoding='utf-8')
m=(ROOT/'ui'/'main_window.py').read_text(encoding='utf-8')
for token in ['executive_snapshot','daily_trend','product_abc','customer_segments','business_forecast','risk_alerts']: assert token in s,token
for token in ['Phân tích ABC sản phẩm','Phân khúc khách hàng','Cảnh báo quản trị','Dự báo 14 ngày']: assert token in p,token
assert 'BIPage' in m
print('=== BUSINESS INTELLIGENCE MODULE119 CHECK PASS ===')
