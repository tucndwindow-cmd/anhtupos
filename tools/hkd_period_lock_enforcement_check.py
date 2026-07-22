from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
hkd = (ROOT / "services" / "hkd_accounting_service.py").read_text(encoding="utf-8")
invoice = (ROOT / "services" / "invoice_service.py").read_text(encoding="utf-8")
purchase = (ROOT / "services" / "purchase_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "hkd_accounting_page.py").read_text(encoding="utf-8")

for token in [
    "locked_period_for_date",
    "locked_period_overlapping",
    "assert_accounting_date_open",
    "assert_accounting_range_open",
    "sale_book_date",
    "purchase_book_date",
    "Khóa kỳ kế toán",
    "Mở khóa kỳ kế toán",
]:
    assert token in hkd, token

assert "assert_accounting_range_open" in invoice
assert "assert_accounting_date_open" in invoice
assert "sale_book_date" in invoice
assert "purchase_book_date" in purchase
assert "xóa hóa đơn" in page
assert "trả hàng" in page
assert "xóa phiếu nhập" in page

print("=== HKD PERIOD LOCK ENFORCEMENT CHECK PASS ===")
