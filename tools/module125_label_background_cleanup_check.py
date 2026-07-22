from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sales=(ROOT/"ui/pages/sales_page.py").read_text(encoding="utf-8")
polish=(ROOT/"ui/ui_polish.py").read_text(encoding="utf-8")
for token in [
    "QLabel { background:transparent; border:none; }",
    "totalCaption", "totalValue", "shortcutHint",
    "background:#2563EB; color:#FFFFFF",
]: assert token in sales, token
for token in [
    "Prevent inherited QWidget backgrounds",
    'if "background" not in label_style.lower()',
    "setAutoFillBackground(False)",
]: assert token in polish, token
print("=== MODULE125 LABEL BACKGROUND CLEANUP CHECK PASS ===")
