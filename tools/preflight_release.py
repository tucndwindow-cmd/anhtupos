from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHECKS = [
    ("release_metadata_consistency_check", [sys.executable, "tools/release_metadata_consistency_check.py"]),
    ("transaction_atomicity_test", [sys.executable, "tools/transaction_atomicity_test.py"]),
    ("schema_consolidation_check", [sys.executable, "tools/schema_consolidation_check.py"]),
    ("support_bundle_safety_check", [sys.executable, "tools/support_bundle_safety_check.py"]),
    ("dashboard_pro_check", [sys.executable, "tools/dashboard_pro_check.py"]),
    ("release_check", [sys.executable, "tools/release_check.py"]),
    ("ui_geometry_check", [sys.executable, "tools/ui_geometry_check.py"]),
    ("ui_table_regression_check", [sys.executable, "tools/ui_table_regression_check.py"]),
    ("ui_text_geometry_check", [sys.executable, "tools/ui_text_geometry_check.py"]),
    ("business_smoke_test", [sys.executable, "tools/business_smoke_test.py"]),
    ("final_acceptance_check", [sys.executable, "tools/final_acceptance_check.py"]),
    ("production_stability_check", [sys.executable, "tools/production_stability_check.py"]),
    ("production_health_check", [sys.executable, "tools/production_health_check.py"]),
    ("update_safety_check", [sys.executable, "tools/update_safety_check.py"]),
    ("update_smoke_test", [sys.executable, "tools/update_smoke_test.py"]),
    ("diagnostics_safety_check", [sys.executable, "tools/diagnostics_safety_check.py"]),
    ("diagnostics_smoke_test", [sys.executable, "tools/diagnostics_smoke_test.py"]),
]


def run_check(name: str, cmd: list[str], timeout: int = 90) -> bool:
    print(f"\n=== {name} ===")
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    try:
        result = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"[FAIL] {name} quá thời gian {timeout}s")
        return False
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    if result.returncode != 0:
        print(f"[FAIL] {name}")
        return False
    print(f"[OK] {name}")
    return True


def main() -> int:
    print("ANTU POS - PREFLIGHT RELEASE CHECK")
    print(f"Project: {ROOT}")
    ok = True
    for name, cmd in CHECKS:
        ok = run_check(name, cmd) and ok

    # UI runtime check cần PySide6/offscreen; chạy nếu có PySide6.
    try:
        import PySide6  # noqa: F401
        ok = run_check("ui_runtime_check", [sys.executable, "tools/ui_runtime_check.py"], timeout=120) and ok
    except Exception:
        print("\n=== ui_runtime_check ===")
        print("[SKIP] PySide6 chưa có trong môi trường này. Khi chạy trên Windows, run_full_checks.bat sẽ cài requirements và chạy lại.")

    print("\n=== PREFLIGHT RESULT ===")
    if ok:
        print("PASS - Có thể build release/installer.")
        return 0
    print("FAILED - Cần sửa lỗi trước khi build.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
