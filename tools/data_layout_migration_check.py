from __future__ import annotations

import os
import sqlite3
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def make_db(path: Path, marker: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE marker(value TEXT)")
    conn.execute("INSERT INTO marker(value) VALUES(?)", (marker,))
    conn.commit()
    conn.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LOCALAPPDATA"] = tmp
        from core import paths
        from core.data_layout import (
            LEGACY_ARCHIVE_DIR,
            LEGACY_LICENSE_PATH,
            LEGACY_MACHINE_ID_PATH,
            normalize_legacy_data_layout,
        )

        paths.ensure_app_dirs()
        make_db(paths.OLD_DB_PATH, "legacy-db")
        LEGACY_LICENSE_PATH.write_text("LEGACY-LICENSE", encoding="utf-8")
        LEGACY_MACHINE_ID_PATH.write_text("LEGACY-MACHINE", encoding="utf-8")

        result = normalize_legacy_data_layout()
        assert paths.DB_PATH.exists()
        assert paths.LICENSE_PATH.read_text(encoding="utf-8") == "LEGACY-LICENSE"
        assert paths.MACHINE_ID_PATH.read_text(encoding="utf-8") == "LEGACY-MACHINE"
        assert not paths.OLD_DB_PATH.exists()
        assert not LEGACY_LICENSE_PATH.exists()
        assert not LEGACY_MACHINE_ID_PATH.exists()
        assert list(LEGACY_ARCHIVE_DIR.rglob("*.*"))
        assert result["layout_version"] == 2

        # Chạy lần hai phải an toàn và không làm thay đổi dữ liệu chính.
        before = paths.DB_PATH.read_bytes()
        normalize_legacy_data_layout()
        assert paths.DB_PATH.read_bytes() == before

    print("=== DATA LAYOUT MIGRATION CHECK PASS ===")


if __name__ == "__main__":
    main()
