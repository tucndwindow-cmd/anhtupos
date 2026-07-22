from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

required = [
    ROOT / "services" / "hkd_accounting_service.py",
    ROOT / "ui" / "pages" / "hkd_accounting_page.py",
    ROOT / "assets" / "nav" / "hkd_accounting.svg",
]
for path in required:
    assert path.exists(), f"Missing: {path}"

service = (ROOT / "services" / "hkd_accounting_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "hkd_accounting_page.py").read_text(encoding="utf-8")
main = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")
sidebar = (ROOT / "ui" / "widgets" / "sidebar.py").read_text(encoding="utf-8")

for token in [
    "S1a-HKD", "S2a-HKD", "hkd_accounting_profile",
    "hkd_accounting_adjustments", "hkd_accounting_period_locks",
    "export_book_excel", "export_book_pdf", "_completed_sale_items",
    "group_s2a_entries", "sales_return_items", "sale_items",
    "preparer_name", "owner_name", "signing_place",
    "_signature_date_line",
]:
    assert token in service, token

for token in [
    "Cấu hình hộ KD", "Thêm điều chỉnh", "Khóa kỳ",
    "Xuất Excel", "Xuất PDF",
]:
    assert token in page, token

assert "HKDAccountingPage" in main
assert '("hkd_accounting", "Sổ kế toán HKD")' in sidebar
print("=== HKD ACCOUNTING S1A/S2A CHECK PASS ===")
