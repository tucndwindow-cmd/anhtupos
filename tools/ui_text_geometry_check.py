from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
bad = []
emoji_chars = "➕🗑📄💾🖨🔍⚠️🔧👁✏️📥📜🏷🧾📊💰📦👥📈🏪🔒🔄🧰💳📝👤🚚"

for path in (ROOT / "ui").rglob("*.py"):
    text = path.read_text(encoding="utf-8", errors="ignore")
    rel = path.relative_to(ROOT)
    # Không cấm hoàn toàn ký hiệu trong sidebar brand/icon đơn giản, nhưng cấm trong QPushButton/placeholder/dialog title.
    for line_no, line in enumerate(text.splitlines(), 1):
        if any(ch in line for ch in emoji_chars):
            if "QPushButton" in line or "setPlaceholderText" in line or "setWindowTitle" in line or "QLabel(" in line:
                bad.append(f"{rel}:{line_no}: còn emoji/icon có thể lệch font")
    if "setFixedSize(72, 36)" in text:
        bad.append(f"{rel}: còn nút 72x36, nên dùng 72x38 trở lên")
    if "setDefaultSectionSize(42)" in text and "setCellWidget" in text:
        bad.append(f"{rel}: bảng có widget nhưng row 42")

if bad:
    print("=== UI TEXT GEOMETRY CHECK FAILED ===")
    for item in bad[:40]:
        print("-", item)
    sys.exit(1)

print("=== UI TEXT GEOMETRY CHECK PASS ===")
