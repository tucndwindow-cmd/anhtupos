from pathlib import Path
import sys
root = Path(__file__).resolve().parents[1]
ps1 = (root/"tools"/"windows_installer_rc_test.ps1").read_text(encoding="utf-8-sig")
iss = (root/"installer"/"ANTU_POS_Setup.iss").read_text(encoding="utf-8")
errors=[]
if "/DIR=" in ps1: errors.append("Test còn truyền /DIR")
if "InstallLocation" not in ps1: errors.append("Thiếu đọc InstallLocation")
if "'C:\\Program'" not in ps1: errors.append("Thiếu chặn C:\\Program")
if "3.1.3" not in iss: errors.append("Installer chưa đồng bộ 3.1.3")
if errors:
    print("WINDOWS INSTALL PATH CHECK FAIL")
    [print(" -", e) for e in errors]
    sys.exit(1)
print("WINDOWS INSTALL PATH CHECK PASS")
