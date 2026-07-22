from __future__ import annotations
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

with tempfile.TemporaryDirectory(prefix='antu139_') as tmp:
    os.environ['LOCALAPPDATA'] = tmp
    from core.paths import ensure_app_dirs
    ensure_app_dirs()
    import database
    database.init_db()
    from core.self_diagnostics import run_self_diagnostics
    report = run_self_diagnostics()
    keys = {item['key'] for item in report['items']}
    required = {'database','storage','backup','license','update','printer'}
    assert required <= keys, (required, keys)
    db = next(item for item in report['items'] if item['key']=='database')
    assert db['status'] == 'ok', db
print('MODULE139_SELF_DIAGNOSTICS_PASS')
