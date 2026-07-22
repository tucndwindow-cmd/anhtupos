from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
settings = (ROOT / "ui/pages/settings_page.py").read_text(encoding="utf-8")
dashboard = (ROOT / "ui/pages/dashboard_page.py").read_text(encoding="utf-8")
for token in ["background:#2563EB", "Mở trang tải bản cập nhật", "background:#16A34A", "Mở Facebook hỗ trợ"]:
    assert token in settings, token
for token in ["available_width = max(120.0", "payment_panel.setMaximumHeight(245)", "self.activity_panel.setMaximumHeight(225)", "row.setMinimumHeight(27)", "for item in activities[:5]"]:
    assert token in dashboard, token
print("=== MODULE121 DASHBOARD SETTINGS UI FIX CHECK PASS ===")
