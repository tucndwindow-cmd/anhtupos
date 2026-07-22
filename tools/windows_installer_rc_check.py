from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def main() -> None:
    version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]
    iss_path = ROOT / "installer" / "ANTU_POS_Setup.iss"
    ps1_path = ROOT / "tools" / "windows_installer_rc_test.ps1"
    doc_path = ROOT / "MODULE86_WINDOWS_INSTALLER_RC.txt"
    for path in (iss_path, ps1_path, doc_path):
        if not path.exists():
            fail(f"Thiếu file RC: {path.relative_to(ROOT)}")

    iss = iss_path.read_text(encoding="utf-8")
    required = {
        f'#define MyAppVersion "{version}"': "Version installer chưa đồng bộ",
        "UsePreviousAppDir=yes": "Chưa bật nâng cấp tại chỗ",
        "SetupLogging=yes": "Chưa bật setup logging",
        "MinVersion=10.0.17763": "Chưa khai báo Windows tối thiểu",
        "GetSpaceOnDisk64": "Chưa kiểm tra dung lượng ổ đĩa",
        "CheckForMutexes": "Chưa kiểm tra ứng dụng đang chạy",
        "{localappdata}\\AN TU POS": "Chưa tách thư mục dữ liệu",
        "InitializeUninstall": "Chưa kiểm tra trước khi uninstall",
        "MODULE86_WINDOWS_INSTALLER_RC.txt": "Chưa đóng gói tài liệu RC",
    }
    for token, message in required.items():
        if token not in iss:
            fail(message)

    app_id = re.search(r'#define\s+MyAppId\s+"\{([0-9A-Fa-f-]+)\}"', iss)
    if not app_id:
        fail("AppId không phải GUID hợp lệ")
    guid = app_id.group(1)
    if not re.fullmatch(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}", guid):
        fail("Định dạng AppId GUID không hợp lệ")

    uninstall_block = iss.split("[UninstallDelete]", 1)[-1]
    if re.search(r"(?:Name|Type):.*\{localappdata\}", uninstall_block, re.I):
        fail("Installer có nguy cơ xóa AppData khi uninstall")

    ps1 = ps1_path.read_text(encoding="utf-8")
    for token in ("/VERYSILENT", "/LOG=", "Test-Path $DataDir", "UninstallString", "SHA256"):
        if token not in ps1:
            fail(f"PowerShell RC test thiếu bước: {token}")

    print("=== WINDOWS INSTALLER RC CHECK PASS ===")


if __name__ == "__main__":
    main()
