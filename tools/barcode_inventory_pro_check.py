from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "inventory_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "inventory_page.py").read_text(encoding="utf-8")
sales = (ROOT / "services" / "sales_service.py").read_text(encoding="utf-8")

for token in [
    "product_barcodes", "add_product_barcode",
    "find_inventory_product_by_barcode", "inventory_forecast_rows",
    "list_inventory_movements_filtered",
    "export_inventory_movements_excel",
]:
    assert token in service, token

for token in [
    "BarcodeManagerDialog", "ForecastDialog",
    "Mã vạch phụ", "Dự báo nhập hàng",
    "Nhật ký biến động kho", "Âm kho", "Hết hàng",
]:
    assert token in page, token

assert "find_inventory_product_by_barcode" in sales
print("=== BARCODE INVENTORY PRO MODULE117 CHECK PASS ===")
