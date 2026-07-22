from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
checks: list[tuple[str, bool]] = []

def check(name: str, ok: bool) -> None:
    checks.append((name, bool(ok)))
    print(f"[{'OK' if ok else 'FAIL'}] {name}")

for path in ROOT.rglob('*.py'):
    if '__pycache__' in path.parts:
        continue
    try:
        ast.parse(path.read_text(encoding='utf-8'))
    except Exception as exc:
        print(f'[FAIL] Python syntax: {path.relative_to(ROOT)}: {exc}')
        raise SystemExit(1)
check('Python syntax', True)

login = (ROOT / 'ui/login_dialog.py').read_text(encoding='utf-8')
check('Login stylesheet khong chen Python vao QSS', 'apply_dialog_readability(self)\n            QDialog' not in login)
paths = (ROOT / 'core/paths.py').read_text(encoding='utf-8')
check('app_data_dir compatibility helper', 'def app_data_dir()' in paths)
app = (ROOT / 'mobile_server/app.py').read_text(encoding='utf-8')
check('Mobile API pair endpoint', "@app.post('/api/v1/pair')" in app)
check('Realtime revision endpoint', "@app.get('/api/v1/sync/status')" in app)
check('SQLite revision connection close', 'conn.close()' in app)
check('GitHub workflow', (ROOT / '.github/workflows/build_android_apk.yml').exists())
check('Codemagic workflow', (ROOT / 'codemagic.yaml').exists())
pubspec = (ROOT / 'mobile_app/pubspec.yaml').read_text(encoding='utf-8')
check('Android build 31651', 'version: 3.1.6+31651' in pubspec)

if not all(ok for _, ok in checks):
    raise SystemExit(1)
print('\nMODULE151 STABILIZATION CHECK: PASS')
