import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
manifest = json.loads((ROOT / "update_manifest_sample.json").read_text(encoding="utf-8"))
release_bat = (ROOT / "build_release.bat").read_text(encoding="utf-8", errors="ignore")
installer_bat = (ROOT / "build_installer.bat").read_text(encoding="utf-8", errors="ignore")
final_bat = (ROOT / "build_final_release.bat").read_text(encoding="utf-8", errors="ignore")
iss = (ROOT / "installer/ANTU_POS_Setup.iss").read_text(encoding="utf-8", errors="ignore")

assert version["version"] == "3.1.3"
assert version["module"] == "Module126"
assert manifest["version"] == "3.1.3"
assert "ANTU_POS_Professional_v3.1.3_Update.zip" in release_bat
assert "ANTU_POS_Setup_v3.1.3.exe" in installer_bat
assert "ANTU_POS_Setup_v3.1.3.exe" in final_bat
assert '#define MyAppVersion "3.1.3"' in iss
assert "OutputBaseFilename=ANTU_POS_Setup_v3.1.3" in iss
assert "VersionInfoVersion=3.1.3" in iss
print("=== MODULE126 BUILD METADATA SYNC CHECK PASS ===")
