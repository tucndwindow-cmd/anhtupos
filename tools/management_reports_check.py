from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "report_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "reports_page.py").read_text(encoding="utf-8")

for token in [
    "profit_by_product_rows", "profit_by_category_rows",
    "hourly_sales_rows", "monthly_sales_rows",
    "inventory_value_by_category_rows", "management_snapshot",
]:
    assert token in service, token

for token in [
    "Lợi nhuận theo sản phẩm", "Lợi nhuận theo danh mục",
    "Doanh thu theo khung giờ", "Doanh thu theo tháng",
    "Giá trị tồn theo danh mục", "TrendChart",
]:
    assert token in page, token

print("=== MANAGEMENT REPORTS MODULE114 CHECK PASS ===")
