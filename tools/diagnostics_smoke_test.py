from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="antu_diag_test_")

from core.migrations import run_migrations
from core.system_diagnostics import build_diagnostic_report, export_diagnostic_report, startup_health_summary


def main() -> int:
    run_migrations(create_backup=False)
    report = build_diagnostic_report()
    assert report["application"]["name"] == "AN TU POS"
    assert report["database"]["exists"] is True
    assert report["database"]["valid"] is True
    assert isinstance(report["backup"]["count"], int)
    assert "storage" in report
    assert "update" in report

    health = startup_health_summary()
    assert isinstance(health["issues"], list)

    target = Path(tempfile.mkdtemp(prefix="antu_diag_out_")) / "report.json"
    out = export_diagnostic_report(target)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["database"]["valid"] is True
    assert "password" not in json.dumps(data).lower()

    print("=== DIAGNOSTICS SMOKE TEST PASS ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
