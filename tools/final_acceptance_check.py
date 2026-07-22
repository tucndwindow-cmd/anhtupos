from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_INFO = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
VERSION = VERSION_INFO.get("version", "")
MODULE = VERSION_INFO.get("module", "")

bad = []

required_docs = [
    "CHECKLIST_UI_THUONG_MAI_2026.txt",
    "HUONG_DAN_KIEM_TRA_VA_BUILD_MODULE61.txt",
    "run_full_checks.bat",
    "build_release.bat",
    "build_installer.bat",
]
for rel in required_docs:
    if not (ROOT / rel).exists():
        bad.append(f"Thiếu {rel}")

# Kiểm tra version đồng bộ trong các file build quan trọng.
for rel in ["build_release.bat", "build_installer.bat", "installer/ANTU_POS_Setup.iss"]:
    p = ROOT / rel
    if p.exists():
        text = p.read_text(encoding="utf-8", errors="ignore")
        if VERSION not in text:
            bad.append(f"{rel} chưa có version {VERSION}")

# Chặn lỗi UI cũ quay lại.
ui_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (ROOT / "ui").rglob("*.py"))
if "setSectionResizeMode(table.columnCount() - 1, QHeaderView.Stretch)" in ui_text:
    bad.append("ui_polish vẫn ép cột cuối thành Stretch")
if "len(self.COLUMNS), 176" in ui_text and "Reset điểm" in ui_text:
    bad.append("Có nguy cơ cột thao tác khách hàng quá hẹp")
if re.search(r"QPushButton\(\"[^\"]*[➕🗑📄💾🖨🔍⚠️🔧👁✏️]", ui_text):
    bad.append("Còn emoji/icon trong QPushButton")

# Kiểm tra tool kiểm thử đầy đủ.
tools = [
    "release_check.py",
    "ui_geometry_check.py",
    "ui_table_regression_check.py",
    "ui_text_geometry_check.py",
    "business_smoke_test.py",
    "preflight_release.py",
    "final_acceptance_check.py",
    "production_health_check.py",
    "production_stability_check.py",
    "update_smoke_test.py",
    "update_safety_check.py",
    "diagnostics_smoke_test.py",
    "diagnostics_safety_check.py",
    "rc1_full_system_audit.py",
    "prepare_update_server_release.py",
    "update_server_smoke_test.py",
    "check_update_server.py",
]
for name in tools:
    if not (ROOT / "tools" / name).exists():
        bad.append(f"Thiếu tools/{name}")

if bad:
    print("=== FINAL ACCEPTANCE CHECK FAILED ===")
    for item in bad:
        print("-", item)
    sys.exit(1)

print(f"=== FINAL ACCEPTANCE CHECK PASS - {MODULE} / v{VERSION} ===")
