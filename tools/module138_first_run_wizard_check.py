from __future__ import annotations

import tempfile
from pathlib import Path


def static_check() -> None:
    root = Path(__file__).resolve().parents[1]
    wizard = (root / 'ui' / 'first_run_wizard.py').read_text(encoding='utf-8')
    app = (root / 'core' / 'app.py').read_text(encoding='utf-8')
    migrations = (root / 'core' / 'migrations.py').read_text(encoding='utf-8')
    settings = (root / 'services' / 'settings_service.py').read_text(encoding='utf-8')
    assert 'class FirstRunWizard' in wizard
    assert 'complete_first_run_setup' in wizard
    assert 'if not is_first_run_completed()' in app
    assert 'migration_022_first_run_setup' in migrations
    assert 'BEGIN IMMEDIATE' in settings
    assert 'first_run_completed=1' in settings


if __name__ == '__main__':
    static_check()
    print('MODULE138_FIRST_RUN_WIZARD_CHECK_PASS')
