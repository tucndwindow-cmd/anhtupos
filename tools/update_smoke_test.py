from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="antu_update_test_appdata_")

from core.updater import (
    validate_manifest,
    validate_update_package,
    install_package_now,
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="antu_update_test_"))
    package = root / "package.zip"
    target = root / "program"
    target.mkdir()
    (target / "old.txt").write_text("old", encoding="utf-8")
    (target / "version.json").write_text('{"version":"2.0.59"}', encoding="utf-8")

    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("AN TU POS/version.json", json.dumps({"version": "2.0.60"}))
        z.writestr("AN TU POS/new.txt", "new")
        z.writestr("AN TU POS/core/example.py", "VALUE=60")

    manifest = validate_manifest({
        "app": "AN TU POS",
        "channel": "stable",
        "version": "2.0.60",
        "package_url": str(package),
        "sha256": sha256(package),
        "notes": ["test"],
    }, expected_channel="stable")

    info = validate_update_package(package, manifest)
    assert info["package_version"] == "2.0.60"
    assert info["file_count"] == 3

    install_package_now(package, target, manifest)
    assert (target / "new.txt").read_text(encoding="utf-8") == "new"
    assert json.loads((target / "version.json").read_text(encoding="utf-8"))["version"] == "2.0.60"

    # Chặn path traversal.
    bad_zip = root / "bad.zip"
    with zipfile.ZipFile(bad_zip, "w") as z:
        z.writestr("../evil.txt", "evil")
    try:
        validate_update_package(bad_zip)
        raise AssertionError("Không chặn path traversal")
    except ValueError:
        pass

    # Chặn file dữ liệu được bảo vệ.
    data_zip = root / "data.zip"
    with zipfile.ZipFile(data_zip, "w") as z:
        z.writestr("AN TU POS/data/antu_pos.db", "bad")
    try:
        validate_update_package(data_zip)
        raise AssertionError("Không chặn vùng data")
    except ValueError:
        pass

    # Chặn sai SHA.
    wrong = dict(manifest)
    wrong["sha256"] = "0" * 64
    try:
        validate_update_package(package, wrong)
        raise AssertionError("Không phát hiện SHA sai")
    except ValueError:
        pass

    print("=== UPDATE SMOKE TEST PASS ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
