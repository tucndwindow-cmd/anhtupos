from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
bad = []

for path in (ROOT / "ui" / "pages").rglob("*.py"):
    text = path.read_text(encoding="utf-8", errors="ignore")
    rel = path.relative_to(ROOT)
    for m in re.finditer(r"setDefaultSectionSize\((\d+)\)", text):
        n = int(m.group(1))
        if n < 42 or n > 64:
            bad.append(f"{rel}: row height bất thường {n}")
    if "setCellWidget" in text and "ResizeToContents" in text and "QSpinBox" in text:
        if "labels_page.py" in str(rel):
            bad.append(f"{rel}: cần tránh ResizeToContents với QSpinBox trong bảng")
    if "len(self.COLUMNS), 176" in text and ("Reset điểm" in text or "setCellWidget" in text):
        bad.append(f"{rel}: cột thao tác có thể quá hẹp")
    if "QPushButton" in text and "setCellWidget" in text and "setDefaultSectionSize(44)" in text:
        bad.append(f"{rel}: bảng có nút nhưng row height 44")

if bad:
    print("=== UI GEOMETRY CHECK FAILED ===")
    for item in bad:
        print("-", item)
    sys.exit(1)

print("=== UI GEOMETRY CHECK PASS ===")
