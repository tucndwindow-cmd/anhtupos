from __future__ import annotations

import json
import os
import tempfile
import zipfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="antu_support_check_") as tmp:
        tmp_path = Path(tmp)
        os.environ["LOCALAPPDATA"] = str(tmp_path)
        # Import sau khi đổi LOCALAPPDATA để không đụng dữ liệu thật.
        from core.paths import ensure_app_dirs, LOG_DIR
        from core.system_diagnostics import export_support_bundle

        ensure_app_dirs()
        (LOG_DIR / "antu_pos_runtime.log").write_text("runtime test\n", encoding="utf-8")
        (LOG_DIR / "updater.log").write_text("updater test\n", encoding="utf-8")
        output = export_support_bundle(tmp_path / "support.zip")
        assert output.exists()
        with zipfile.ZipFile(output, "r") as zf:
            names = set(zf.namelist())
            forbidden = {"antu_pos.db", "license.key", "machine.id", "license_state.json"}
            assert not any(Path(name).name in forbidden for name in names), names
            assert "diagnostic_report.json" in names
            report = json.loads(zf.read("diagnostic_report.json").decode("utf-8"))
            assert report["privacy"]["database_included"] is False
            assert report["privacy"]["license_included"] is False
            assert report["privacy"]["machine_id_included"] is False
    print("=== SUPPORT BUNDLE SAFETY CHECK PASS ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
