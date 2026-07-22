from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
bad = []

diag = (ROOT / "core" / "system_diagnostics.py").read_text(encoding="utf-8", errors="ignore")
app = (ROOT / "core" / "app.py").read_text(encoding="utf-8", errors="ignore")
settings = (ROOT / "ui" / "pages" / "settings_page.py").read_text(encoding="utf-8", errors="ignore")

for token in [
    "database_health",
    "update_health",
    "build_diagnostic_report",
    "export_diagnostic_report",
    "startup_health_summary",
]:
    if token not in diag:
        bad.append("system_diagnostics.py thiếu " + token)

if "Không có dữ liệu nào bị tự động xóa hoặc khôi phục" not in app:
    bad.append("core/app.py thiếu cảnh báo an toàn dữ liệu")
if "Xuất báo cáo kỹ thuật" not in settings:
    bad.append("settings_page.py thiếu nút xuất báo cáo")
if "Mở thư mục backup" not in settings:
    bad.append("settings_page.py thiếu nút mở backup")

for forbidden in ["DELETE FROM", "DROP TABLE", "os.remove(", "shutil.rmtree(DB_PATH"]:
    if forbidden in diag:
        bad.append("system_diagnostics.py chứa thao tác phá hủy: " + forbidden)

if bad:
    print("=== DIAGNOSTICS SAFETY CHECK FAILED ===")
    for item in bad:
        print("-", item)
    sys.exit(1)

print("=== DIAGNOSTICS SAFETY CHECK PASS ===")
