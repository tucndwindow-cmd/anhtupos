from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"

CHECKS = [
    ("Business smoke", "business_smoke_test.py", {}),
    ("Transaction atomicity", "transaction_atomicity_test.py", {}),
    ("Schema consolidation", "schema_consolidation_check.py", {}),
    ("Backup/restore", "backup_restore_hardening_check.py", {}),
    ("Update rollback/smoke", "update_smoke_test.py", {}),
    ("Large-data stress", "large_data_stress_test.py", {
        "ANTU_STRESS_PRODUCTS": os.environ.get("ANTU_GATE_PRODUCTS", "6000"),
        "ANTU_STRESS_SALES": os.environ.get("ANTU_GATE_SALES", "5000"),
    }),
]


def main() -> int:
    failures = []
    for label, filename, extra_env in CHECKS:
        print(f"\n=== {label} ===", flush=True)
        env = os.environ.copy()
        env.update(extra_env)
        result = subprocess.run([sys.executable, str(TOOLS / filename)], cwd=ROOT, env=env)
        if result.returncode:
            failures.append(label)
    if failures:
        print("\n=== PRODUCTION STRESS & RECOVERY GATE FAILED ===")
        print("Không đạt: " + ", ".join(failures))
        return 1
    print("\n=== PRODUCTION STRESS & RECOVERY GATE PASS ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
