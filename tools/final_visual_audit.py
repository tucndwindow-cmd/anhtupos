from pathlib import Path
import re, sys
ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
issues = []
checked = 0
for path in UI.rglob("*.py"):
    text = path.read_text(encoding="utf-8", errors="ignore")
    checked += 1
    for m in re.finditer(r"font-size\s*:\s*(\d+)px", text, re.I):
        if int(m.group(1)) < 11:
            issues.append(f"{path.relative_to(ROOT)}: font-size {m.group(1)}px quá nhỏ")
    for m in re.finditer(r"\.setFixedHeight\((\d+)\)", text):
        if int(m.group(1)) < 30:
            issues.append(f"{path.relative_to(ROOT)}: fixed height {m.group(1)}px cần rà soát")
    if path.name == "settings_page.py" and 'setObjectName("navBtn")' in text:
        issues.append("settings_page.py: menu Cài đặt quay lại objectName navBtn cũ")
settings = (UI / "pages" / "settings_page.py").read_text(encoding="utf-8", errors="ignore")
for token in ['setObjectName("settingsNavBtn")', "text-align:left", "padding-left:14px",
              "btn.setStyleSheet(self._settings_nav_style(active))"]:
    if token not in settings:
        issues.append(f"settings_page.py: thiếu chuẩn menu Cài đặt: {token}")
print(f"FINAL VISUAL AUDIT: checked {checked} UI Python files")
if issues:
    print("FAIL")
    for item in issues: print(" -", item)
    sys.exit(1)
print("PASS")
