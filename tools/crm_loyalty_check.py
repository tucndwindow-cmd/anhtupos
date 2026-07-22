from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "customer_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "customers_page.py").read_text(encoding="utf-8")
sales = (ROOT / "services" / "sales_service.py").read_text(encoding="utf-8")
invoice = (ROOT / "services" / "invoice_service.py").read_text(encoding="utf-8")

for token in [
    "customer_point_transactions", "member_tier", "customer_code",
    "earn_points_for_sale", "reverse_points_for_return",
    "customer_purchase_history", "customer_point_history",
    "export_customers_excel",
]:
    assert token in service, token

for token in [
    "CustomerDetailDialog", "Lịch sử mua hàng", "Lịch sử điểm",
    "Chưa mua 30 ngày", "Khách VIP", "Xuất Excel",
]:
    assert token in page, token

assert "UPDATE sales SET customer_id" in sales
assert "earn_points_for_sale" in sales
assert "reverse_points_for_return" in invoice
print("=== CRM LOYALTY MODULE115 CHECK PASS ===")
