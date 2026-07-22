from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
checks = []
def check(name, ok):
    checks.append((name, bool(ok)))
    print(("[PASS] " if ok else "[FAIL] ") + name)

version = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
sidebar = (ROOT / "ui/widgets/sidebar.py").read_text(encoding="utf-8")
topbar = (ROOT / "ui/widgets/topbar.py").read_text(encoding="utf-8")
main = (ROOT / "ui/main_window.py").read_text(encoding="utf-8")
polish = (ROOT / "ui/ui_polish.py").read_text(encoding="utf-8")
check("Version >= 3.1.4", tuple(map(int, version.get("version", "0.0.0").split("."))) >= (3, 1, 4))
check("Module >= 145", int(str(version.get("module", "Module0")).replace("Module", "") or 0) >= 145)
check("Dynamic version badge", "_app_version" in sidebar and 'QLabel(f"v{_app_version()}")' in sidebar)
check("Responsive sidebar", "def set_compact" in sidebar and "198 if compact else 226" in sidebar)
check("Responsive topbar", "def set_compact" in topbar and "subtitle_label.setVisible" in topbar)
check("Responsive main shell", "_apply_responsive_shell" in main and "self.width() < 1220" in main)
check("High DPI table polish", "setTextElideMode(Qt.ElideRight)" in polish and "ScrollPerPixel" in polish)
if not all(ok for _, ok in checks):
    raise SystemExit(1)
print("MODULE145 COMMERCIAL UI UX FINAL POLISH: PASS")
