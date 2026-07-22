from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "supplier_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "suppliers_page.py").read_text(encoding="utf-8")
purchase = (ROOT / "services" / "purchase_service.py").read_text(encoding="utf-8")

for token in [
    "supplier_code", "payment_terms_days", "due_date",
    "supplier_purchase_history", "supplier_debt_history",
    "supplier_payment_history", "export_suppliers_excel",
    "overdue_amount",
]:
    assert token in service, token

for token in [
    "SupplierDetailDialog", "Lịch sử nhập hàng", "Lịch sử thanh toán",
    "Nợ quá hạn", "Chưa nhập 30 ngày", "Xuất Excel",
]:
    assert token in page, token

assert "sync_all_suppliers" in purchase
print("=== SUPPLIER MANAGEMENT MODULE116 CHECK PASS ===")
