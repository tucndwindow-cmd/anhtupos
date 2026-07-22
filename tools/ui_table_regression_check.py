from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
bad=[]

polish=(ROOT/"ui"/"ui_polish.py").read_text(encoding="utf-8",errors="ignore")
if "setSectionResizeMode(table.columnCount() - 1, QHeaderView.Stretch)" in polish:
    bad.append("ui_polish.py vẫn ép cột cuối Stretch")

for path in (ROOT/"ui"/"pages").rglob("*.py"):
    text=path.read_text(encoding="utf-8",errors="ignore")
    rel=path.relative_to(ROOT)
    if "setCellWidget" in text and "setDefaultSectionSize(42)" in text:
        bad.append(f"{rel}: bảng có cell widget nhưng hàng chỉ 42px")
    if "QSpinBox" in text and "setCellWidget" in text:
        # cảnh báo các page còn dùng ResizeToContents cho toàn bộ cột sau cột 0
        if re.search(r"for col in range\(1,[^\n]+\):\s*\n\s*self\.table\.horizontalHeader\(\)\.setSectionResizeMode\(col, QHeaderView\.ResizeToContents\)", text):
            bad.append(f"{rel}: QSpinBox trong bảng vẫn dùng ResizeToContents hàng loạt")

if bad:
    print("=== UI TABLE REGRESSION CHECK FAILED ===")
    for x in bad: print("-",x)
    sys.exit(1)
print("=== UI TABLE REGRESSION CHECK PASS ===")
