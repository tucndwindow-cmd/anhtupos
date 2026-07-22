from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
polish = (ROOT / "ui/ui_polish.py").read_text(encoding="utf-8")
style = (ROOT / "theme/style.py").read_text(encoding="utf-8")
asset = ROOT / "assets/icons/chevron_down.svg"
for token in [
    "polish_combo_box", "MODULE124_COMBO_ARROW_FIX",
    "padding-right: 40px", "QComboBox::down-arrow", "setMinimumWidth",
]:
    assert token in polish, token
assert "QComboBox::down-arrow" in style
assert asset.exists() and asset.stat().st_size > 0
print("=== MODULE124 COMBOBOX UI CHECK PASS ===")
