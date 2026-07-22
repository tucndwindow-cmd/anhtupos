from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> None:
    raise AssertionError(message)


def main() -> int:
    version_path = ROOT / "version.json"
    data = json.loads(version_path.read_text(encoding="utf-8"))
    version = str(data.get("version", "")).strip()
    module = str(data.get("module", "")).strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"version.json version không hợp lệ: {version!r}")
    if not re.fullmatch(r"Module\d+", module):
        fail(f"version.json module không hợp lệ: {module!r}")

    expected_setup = f"ANTU_POS_Setup_v{version}.exe"
    expected_update = f"ANTU_POS_Professional_v{version}_Update.zip"

    manifest_path = ROOT / "update_manifest_sample.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if str(manifest.get("version", "")).strip() != version:
        fail("update_manifest_sample.json không đồng bộ version.json")

    text_files = {
        "build_release.bat": ROOT / "build_release.bat",
        "build_installer.bat": ROOT / "build_installer.bat",
        "build_final_release.bat": ROOT / "build_final_release.bat",
        "installer/ANTU_POS_Setup.iss": ROOT / "installer" / "ANTU_POS_Setup.iss",
    }
    contents = {name: path.read_text(encoding="utf-8", errors="ignore") for name, path in text_files.items()}

    if expected_update not in contents["build_release.bat"]:
        fail(f"build_release.bat thiếu {expected_update}")
    if expected_setup not in contents["build_installer.bat"]:
        fail(f"build_installer.bat thiếu {expected_setup}")
    if expected_setup not in contents["build_final_release.bat"]:
        fail(f"build_final_release.bat thiếu {expected_setup}")

    iss = contents["installer/ANTU_POS_Setup.iss"]
    required_iss = [
        f'#define MyAppVersion "{version}"',
        f"OutputBaseFilename=ANTU_POS_Setup_v{version}",
        f"VersionInfoVersion={version}",
    ]
    for token in required_iss:
        if token not in iss:
            fail(f"Installer metadata thiếu: {token}")

    print("=== RELEASE METADATA CONSISTENCY CHECK PASS ===")
    print(f"Version: {version} | Module: {module}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
