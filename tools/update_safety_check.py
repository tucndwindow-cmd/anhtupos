from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
bad = []

updater = (ROOT / "core" / "updater.py").read_text(encoding="utf-8", errors="ignore")
runner = (ROOT / "updater_runner.py").read_text(encoding="utf-8", errors="ignore")
spec = (ROOT / "ANTU_POS.spec").read_text(encoding="utf-8", errors="ignore")

required_updater = [
    "installed_waiting_startup",
    "confirm_update_startup",
    "rollback_program_files",
    "UPDATE_STATE_FILE",
    "_download_http_resumable",
    "validate_manifest",
    "validate_update_package",
    "_safe_extract_zip",
    "PROTECTED_NAMES",
    "PROTECTED_DIRS",
    "ShellExecuteW",
    "ANTU Updater.exe",
    "Rollback file chương trình hoàn tất",
]
for token in required_updater:
    if token not in updater:
        bad.append("core/updater.py thiếu " + token)

if "install_package_now(package, target_dir, manifest=manifest)" not in runner:
    bad.append("updater_runner.py chưa truyền manifest khi cài")

for token in ["name='AN TU POS'", "name='ANTU Updater'", "updater_runner.py"]:
    if token not in spec:
        bad.append("ANTU_POS.spec thiếu " + token)

if bad:
    print("=== UPDATE SAFETY CHECK FAILED ===")
    for item in bad:
        print("-", item)
    sys.exit(1)

print("=== UPDATE SAFETY CHECK PASS ===")
