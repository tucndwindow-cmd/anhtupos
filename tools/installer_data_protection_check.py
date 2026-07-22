from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
iss = (root / "installer" / "ANTU_POS_Setup.iss").read_text(encoding="utf-8")
bat = (root / "build_installer.bat").read_text(encoding="utf-8")

errors = []
if "[Dirs]" in iss:
    errors.append("Installer còn [Dirs] và có thể chạm vào AppData.")
if 'ValueName: "DataDir"' in iss:
    errors.append("Installer còn ghi DataDir bằng hằng per-user khi chạy elevated.")
if 'Name: "vietnamese"' in iss:
    errors.append("Installer còn phụ thuộc Vietnamese.isl.")
if '#define MyAppId "{{' not in iss:
    errors.append("AppId chưa escape đúng cho Inno Setup.")
if "GetSpaceOnDisk64(Path, FreeBytesAvailable, TotalBytes)" not in iss:
    errors.append("GetSpaceOnDisk64 chưa dùng chữ ký 3 tham số.")
if '".venv\\Scripts\\python.exe" tools\\installer_release_check.py' not in bat:
    errors.append("build_installer.bat chưa dùng Python của .venv.")
if "ANTU_POS_Setup_v3.1.3.exe" not in bat:
    errors.append("build_installer.bat chưa kiểm tra output v3.1.3.")

if errors:
    print("INSTALLER DATA PROTECTION CHECK FAIL")
    for e in errors:
        print(" -", e)
    sys.exit(1)

print("INSTALLER DATA PROTECTION CHECK PASS")
