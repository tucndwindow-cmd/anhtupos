from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
service = (ROOT / "services" / "dashboard_service.py").read_text(encoding="utf-8")
page = (ROOT / "ui" / "pages" / "dashboard_page.py").read_text(encoding="utf-8")
main = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")

for token in [
    "_percent_change", "_payment_mix", "_recent_activity",
    "_outstanding_debt", "average_order", "items_sold", "monthly_revenue",
]:
    assert token in service, token

for token in [
    "KPIWidget", "AreaLineChart", "DonutChart",
    "page_requested", "auto_timer.start(30000)",
    "Thao tác nhanh", "Hoạt động gần đây", "Cảnh báo vận hành",
    "_set_chart_range", "30 ngày",
]:
    assert token in page, token

assert "page.page_requested.connect(self.open_page)" in main
print("=== DASHBOARD PRO 2026 CHECK PASS ===")
