from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "activity_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "activity_page.py").read_text(encoding="utf-8")
auth = (ROOT / "services" / "auth_service.py").read_text(encoding="utf-8")

for token in [
    "start_date", "end_date", "success=None",
    "export_activity_logs_excel", "before_data", "after_data",
]:
    assert token in service, token

for token in [
    "AuditDetailDialog", "Xuất Excel", "Tất cả trạng thái",
    "Nhấp đúp một dòng", "Dữ liệu trước", "Dữ liệu sau",
]:
    assert token in page, token

assert '"Đăng nhập"' in auth
assert 'category="security"' in auth
print("=== AUDIT LOG HARDENING CHECK PASS ===")
