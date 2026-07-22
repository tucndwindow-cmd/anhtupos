from __future__ import annotations

import compileall
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "main.py",
    "database.py",
    "version.json",
    "update_config.json",
    "ANTU_POS.spec",
    "build_release.bat",
    "build_installer.bat",
    "installer/ANTU_POS_Setup.iss",
    "assets/app_icon.ico",
    "assets/app_icon.png",
    "HUONG_DAN_SU_DUNG_NHANH.txt",
    "THONG_TIN_PHAT_HANH.txt",
    "tools/installer_release_check.py",
    "tools/make_release_manifest.py",
    "core/paths.py",
    "core/migrations.py",
    "core/backup_manager.py",
    "core/updater.py",
    "services/cash_session_service.py",
    "services/label_service.py",
    "ui/pages/shifts_page.py",
    "ui/pages/labels_page.py",
]


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"[OK] {message}")


def check_required_files() -> None:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).exists()]
    if missing:
        fail("Thieu file quan trong: " + ", ".join(missing))
    ok("Du file quan trong")


def check_version() -> None:
    data = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
    version = data.get("version")
    if not version:
        fail("version.json thieu version")
    iss = (ROOT / "installer/ANTU_POS_Setup.iss").read_text(encoding="utf-8", errors="ignore")
    if f'MyAppVersion "{version}"' not in iss:
        fail(f"Installer chua dong bo version {version}")
    manifest = json.loads((ROOT / "update_manifest_sample.json").read_text(encoding="utf-8"))
    if manifest.get("version") != version:
        fail(f"update_manifest_sample.json chua dong bo version {version}")
    ok(f"Dong bo version {version}")


def check_update_config() -> None:
    data = json.loads((ROOT / "update_config.json").read_text(encoding="utf-8"))
    for key in ["enabled", "manifest_url", "channel", "check_on_start"]:
        if key not in data:
            fail(f"update_config.json thieu key: {key}")
    if data.get("enabled") and not data.get("manifest_url"):
        fail("Da bat auto update nhung manifest_url dang trong")
    ok("update_config.json hop le")


def check_sample_db() -> None:
    db = ROOT / "antu_pos.db"
    if not db.exists():
        ok("Khong co database mau; database.py se tu tao khi chay lan dau")
        return
    conn = sqlite3.connect(str(db))
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            fail(f"Database mau loi integrity_check: {result}")
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ["products", "sales", "sale_items", "settings"]:
            if table not in tables:
                fail(f"Database mau thieu bang: {table}")
    finally:
        conn.close()
    ok("Database mau hop le")


def check_compile() -> None:
    success = True
    for file_name in ["main.py", "database.py", "license.py", "key_generator.py", "updater_runner.py"]:
        file_path = ROOT / file_name
        if file_path.exists():
            success = compileall.compile_file(str(file_path), quiet=1) and success

    for folder_name in ["core", "services", "ui", "theme", "tools"]:
        folder_path = ROOT / folder_name
        if folder_path.exists():
            success = compileall.compile_dir(str(folder_path), quiet=1) and success

    if not success:
        fail("Compile Python that bai")
    ok("Compile Python PASS")



def check_data_safety() -> None:
    paths = (ROOT / "core/paths.py").read_text(encoding="utf-8", errors="ignore")
    if "%LOCALAPPDATA%" in paths:
        ok("paths.py co ghi chu LOCALAPPDATA")
    if "DATA_DIR = APP_DATA_DIR / \"data\"" not in paths or "DB_PATH = DATA_DIR / \"antu_pos.db\"" not in paths:
        fail("Database that chua duoc co dinh trong AppData/data")
    spec = (ROOT / "ANTU_POS.spec").read_text(encoding="utf-8", errors="ignore")
    if "('antu_pos.db', '.')" in spec and "database mẫu" not in spec:
        fail("ANTU_POS.spec co the dong goi DB that khong ro ghi chu")
    ok("Duong dan du lieu AppData an toan")


def check_build_scripts() -> None:
    version_data = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
    version = str(version_data.get("version", "")).strip()
    if not version:
        fail("version.json thieu version")

    br = (ROOT / "build_release.bat").read_text(encoding="utf-8", errors="ignore")
    bi = (ROOT / "build_installer.bat").read_text(encoding="utf-8", errors="ignore")
    iss = (ROOT / "installer/ANTU_POS_Setup.iss").read_text(encoding="utf-8", errors="ignore")

    update_name = f"ANTU_POS_Professional_v{version}_Update.zip"
    installer_name = f"ANTU_POS_Setup_v{version}"
    if update_name not in br:
        fail(f"build_release.bat chua dung ten goi v{version}: {update_name}")
    if installer_name not in iss:
        fail(f"Installer output chua dung v{version}: {installer_name}")
    if "Inno Setup 6" not in bi:
        fail("build_installer.bat thieu kiem tra Inno Setup")
    ok(f"Build script va installer hop le v{version}")


def check_ui_static_quality() -> None:
    """Kiểm tra tĩnh một số lỗi UI hay gặp: thiếu import Qt, row height bất thường."""
    ui_root = ROOT / "ui"
    qt_names = {
        "QColor": "QtGui",
        "QFont": "QtGui",
        "QPixmap": "QtGui",
        "QIcon": "QtGui",
        "QDate": "QtCore",
        "QTimer": "QtCore",
    }
    bad = []
    import re
    for path in ui_root.rglob("*.py"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        head = "\n".join(text.splitlines()[:70])
        for name in qt_names:
            if re.search(rf"\\b{name}\\b", text) and name not in head:
                bad.append(f"{path.relative_to(ROOT)} thieu import {name}")
        for m in re.finditer(r"setDefaultSectionSize\\((\\d+)\\)", text):
            n = int(m.group(1))
            if n < 42 or n > 60:
                bad.append(f"{path.relative_to(ROOT)} row height bat thuong {n}")
    if bad:
        fail("UI static quality loi: " + "; ".join(bad[:8]))
    ok("UI static quality PASS")


def check_ui_runtime_tool_exists() -> None:
    if not (ROOT / "tools" / "ui_runtime_check.py").exists():
        fail("Thieu tools/ui_runtime_check.py")
    ok("Co cong cu ui_runtime_check.py")


def check_business_smoke_tool_exists() -> None:
    if not (ROOT / "tools" / "business_smoke_test.py").exists():
        fail("Thieu tools/business_smoke_test.py")
    ok("Co cong cu business_smoke_test.py")


def check_ui_geometry_tool() -> None:
    if not (ROOT / "tools" / "ui_geometry_check.py").exists():
        fail("Thieu tools/ui_geometry_check.py")
    ok("Co cong cu ui_geometry_check.py")


def check_ui_table_regression_tool() -> None:
    if not (ROOT / "tools" / "ui_table_regression_check.py").exists():
        fail("Thieu tools/ui_table_regression_check.py")
    ok("Co cong cu ui_table_regression_check.py")


def check_ui_text_geometry_tool() -> None:
    if not (ROOT / "tools" / "ui_text_geometry_check.py").exists():
        fail("Thieu tools/ui_text_geometry_check.py")
    ok("Co cong cu ui_text_geometry_check.py")


def check_preflight_tool_exists() -> None:
    if not (ROOT / "tools" / "preflight_release.py").exists():
        fail("Thieu tools/preflight_release.py")
    ok("Co cong cu preflight_release.py")


def check_final_acceptance_tool() -> None:
    if not (ROOT / "tools" / "final_acceptance_check.py").exists():
        fail("Thieu tools/final_acceptance_check.py")
    ok("Co cong cu final_acceptance_check.py")


def check_production_tools() -> None:
    for name in ("production_health_check.py", "production_stability_check.py"):
        if not (ROOT / "tools" / name).exists():
            fail("Thieu tools/" + name)
    ok("Co production health/stability checks")


def check_update_safety_tools() -> None:
    for name in ("update_smoke_test.py", "update_safety_check.py"):
        if not (ROOT / "tools" / name).exists():
            fail("Thieu tools/" + name)
    ok("Co update smoke/safety checks")


def check_diagnostics_tools() -> None:
    for name in ("diagnostics_smoke_test.py", "diagnostics_safety_check.py"):
        if not (ROOT / "tools" / name).exists():
            fail("Thieu tools/" + name)
    ok("Co diagnostics smoke/safety checks")

def check_rc1_audit_tool() -> None:
    if not (ROOT / "tools" / "rc1_full_system_audit.py").exists():
        fail("Thieu tools/rc1_full_system_audit.py")
    ok("Co cong cu RC1 full system audit")


def main() -> None:
    print("=== AN TU POS Release Check Module 146 ===")
    check_required_files()
    check_version()
    check_update_config()
    check_data_safety()
    check_build_scripts()
    check_sample_db()
    check_compile()
    check_ui_static_quality()
    check_ui_runtime_tool_exists()
    check_business_smoke_tool_exists()
    check_ui_geometry_tool()
    check_ui_table_regression_tool()
    check_ui_text_geometry_tool()
    check_preflight_tool_exists()
    check_final_acceptance_tool()
    check_production_tools()
    check_update_safety_tools()
    check_diagnostics_tools()
    check_rc1_audit_tool()
    print("=== RELEASE CHECK PASS ===")


if __name__ == "__main__":
    main()
