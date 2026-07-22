from __future__ import annotations

"""Static commercial UI audit for Module 83.

The audit intentionally does not require a display server. It catches regressions
that commonly produce clipped text, unreadable buttons or inconsistent styling.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
STYLE = (ROOT / "theme" / "style.py").read_text(encoding="utf-8")
POLISH = (ROOT / "ui" / "ui_polish.py").read_text(encoding="utf-8")

required = {
    "commercial button height": "min-height: 38px",
    "table header height": "min-height: 42px",
    "disabled button contrast": "QPushButton:disabled",
    "danger role": "QPushButton#dangerPrimary",
    "focus visibility": "QPushButton:focus",
    "high-DPI label wrapping": "label.setWordWrap(True)",
    "button natural width": "QFontMetrics(btn.font()).horizontalAdvance",
    "commercial status bar": "commercialStatusBar",
}
errors = [name for name, token in required.items() if token not in STYLE + POLISH]

# Reject known unreadable combinations in the global style.
for selector in ("QPushButton#warning", "QPushButton#danger", "QPushButton#secondary"):
    if selector not in STYLE:
        errors.append(f"missing selector {selector}")

# Guard against accidental zero/negative dimensions in UI source.
for path in (ROOT / "ui").rglob("*.py"):
    text = path.read_text(encoding="utf-8", errors="ignore")
    if re.search(r"setMinimum(?:Width|Height)\(\s*-", text):
        errors.append(f"negative minimum geometry: {path.relative_to(ROOT)}")

if errors:
    print("UI COMMERCIAL AUDIT FAIL")
    for error in errors:
        print(" -", error)
    sys.exit(1)
print("UI COMMERCIAL AUDIT PASS")
