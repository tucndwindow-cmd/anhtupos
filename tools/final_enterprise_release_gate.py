from __future__ import annotations
import json, py_compile, sqlite3, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
errors = []
passed = 0

def ok(msg):
    global passed
    passed += 1
    print(f"[OK] {msg}")

def fail(msg):
    errors.append(msg)
    print(f"[FAIL] {msg}")

required = [
    "main.py", "database.py", "ANTU_POS.spec",
    "build_release.bat", "build_installer.bat",
    "installer/ANTU_POS_Setup.iss", "version.json",
    "update_manifest_sample.json", "requirements.txt",
]
for rel in required:
    ok(f"Có {rel}") if (ROOT / rel).exists() else fail(f"Thiếu {rel}")

version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
expected_version = str(version.get("version") or "").strip()
expected_module = str(version.get("module") or "").strip()
ok(f"version.json = {expected_version}") if expected_version else fail("version.json thiếu version")
ok(f"version.json = {expected_module}") if expected_module else fail("version.json thiếu module")

manifest = json.loads((ROOT / "update_manifest_sample.json").read_text(encoding="utf-8"))
ok(f"Manifest stable/{expected_version}") if (
    manifest.get("version") == expected_version
    and manifest.get("channel") == "stable"
) else fail("Sai manifest")

release_bat = (ROOT / "build_release.bat").read_text(encoding="utf-8", errors="ignore")
installer_bat = (ROOT / "build_installer.bat").read_text(encoding="utf-8", errors="ignore")
iss = (ROOT / "installer/ANTU_POS_Setup.iss").read_text(encoding="utf-8", errors="ignore")
checks = [
    (f"ANTU_POS_Professional_v{expected_version}_Update.zip" in release_bat, "gói update"),
    (
        f"ANTU_POS_Setup_v{expected_version}.exe" in installer_bat
        or (
            'set "SETUP_NAME=ANTU_POS_Setup_v%APP_VERSION%"' in installer_bat
            and 'set "SETUP_FILE=%CD%\\release\\%SETUP_NAME%.exe"' in installer_bat
        ),
        "cấu hình setup output",
    ),
    (f'#define MyAppVersion "{expected_version}"' in iss, "installer version"),
    (f"OutputBaseFilename=ANTU_POS_Setup_v{expected_version}" in iss, "installer filename"),
    (f"VersionInfoVersion={expected_version}" in iss, "version info"),
]
for condition, label in checks:
    ok(label) if condition else fail(f"Thiếu {label}")

compiled = 0
with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    for i, path in enumerate(ROOT.rglob("*.py")):
        if ".venv" in path.parts:
            continue
        try:
            py_compile.compile(str(path), cfile=str(temp / f"{i}.pyc"), doraise=True)
            compiled += 1
        except Exception as exc:
            fail(f"Compile lỗi {path.relative_to(ROOT)}: {exc}")
if not any("Compile lỗi" in e for e in errors):
    ok(f"Compile {compiled} file Python")

db = ROOT / "antu_pos.db"
if db.exists():
    conn = sqlite3.connect(db)
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    foreign = conn.execute("PRAGMA foreign_key_check").fetchall()
    conn.close()
    ok("Database integrity = ok") if integrity == "ok" else fail(f"Database integrity: {integrity}")
    ok("Không lỗi khóa ngoại") if not foreign else fail(f"Có {len(foreign)} lỗi khóa ngoại")

features = {
    "ui/pages/dashboard_page.py": ["DashboardPage", "AreaLineChart", "DonutChart"],
    "ui/pages/reports_page.py": ["profit_by_product_rows", "TrendChart"],
    "ui/pages/customers_page.py": ["CustomerDetailDialog", "Lịch sử mua hàng"],
    "ui/pages/suppliers_page.py": ["SupplierDetailDialog", "Lịch sử nhập hàng"],
    "services/hkd_accounting_service.py": ["BOOK_S1A", "BOOK_S2A", "export_book_excel"],
    "ui/pages/hkd_accounting_page.py": ["HKDAccountingPage", "Xuất Excel", "Khóa kỳ"],
    "ui/pages/inventory_page.py": ["BarcodeManagerDialog", "ForecastDialog"],
    "ui/pages/bi_page.py": ["BIPage", "Phân tích BI"],
}
for rel, tokens in features.items():
    path = ROOT / rel
    if not path.exists():
        fail(f"Thiếu {rel}")
        continue
    content = path.read_text(encoding="utf-8", errors="ignore")
    missing = [token for token in tokens if token not in content]
    ok(f"Phân hệ {rel}") if not missing else fail(f"{rel} thiếu {', '.join(missing)}")

for forbidden in ("machine_id.txt", "license.dat", "remember_me.json"):
    matches = list(ROOT.rglob(forbidden))
    ok(f"Không đóng gói {forbidden}") if not matches else fail(f"Còn file runtime {forbidden}")

print("=" * 70)
if errors:
    print(f"FINAL ENTERPRISE RELEASE GATE: FAIL ({len(errors)} lỗi)")
    sys.exit(1)
print(f"FINAL ENTERPRISE RELEASE GATE: PASS ({passed} kiểm tra)")
