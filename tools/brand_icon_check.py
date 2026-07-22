from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
png = ROOT / "assets" / "app_icon.png"
ico = ROOT / "assets" / "app_icon.ico"
spec = (ROOT / "ANTU_POS.spec").read_text(encoding="utf-8")
iss = (ROOT / "installer" / "ANTU_POS_Setup.iss").read_text(encoding="utf-8")
app = (ROOT / "core" / "app.py").read_text(encoding="utf-8")

for path in (png, ico):
    if not path.exists() or path.stat().st_size < 10_000:
        raise SystemExit(f"[FAIL] Icon missing or too small: {path}")

with Image.open(png) as im:
    if im.size != (1024, 1024):
        raise SystemExit(f"[FAIL] PNG must be 1024x1024, got {im.size}")

with Image.open(ico) as im:
    sizes = set(im.info.get("sizes", []))
    required = {(16,16),(32,32),(48,48),(256,256)}
    if not required.issubset(sizes):
        raise SystemExit(f"[FAIL] ICO missing required sizes: {required - sizes}")

required_text = [
    (spec, "icon='assets/app_icon.ico'"),
    (iss, "SetupIconFile=..\\assets\\app_icon.ico"),
    (iss, 'IconFilename: "{app}\\assets\\app_icon.ico"'),
    (app, "app.setWindowIcon"),
    (app, "SetCurrentProcessExplicitAppUserModelID"),
]
for text, token in required_text:
    if token not in text:
        raise SystemExit(f"[FAIL] Missing icon integration token: {token}")

print("=== BRAND ICON CHECK PASS ===")
