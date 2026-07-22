# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules, collect_data_files, collect_dynamic_libs
from pathlib import Path

block_cipher = None

hiddenimports = (collect_submodules('PySide6') + collect_submodules('cryptography') + collect_submodules('fastapi') + collect_submodules('uvicorn') + collect_submodules('pydantic'))
cryptography_datas = collect_data_files('cryptography')
cryptography_binaries = collect_dynamic_libs('cryptography')

added_files = [
    ('version.json', '.'),
    ('update_config.json', '.'),
    ('updater_runner.py', '.'),
    ('HUONG_DAN_SU_DUNG_NHANH.txt', '.'),
    ('THONG_TIN_PHAT_HANH.txt', '.'),
    ('assets', 'assets'),
]

# antu_pos.db chỉ là database mẫu. Dữ liệu thật nằm trong AppData.
if Path('antu_pos.db').exists():
    added_files.append(('antu_pos.db', '.'))

app_analysis = Analysis(
    ['main.py'],
    pathex=[],
    binaries=cryptography_binaries,
    datas=added_files + cryptography_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

app_pyz = PYZ(app_analysis.pure, app_analysis.zipped_data, cipher=block_cipher)

app_exe = EXE(
    app_pyz,
    app_analysis.scripts,
    [],
    exclude_binaries=True,
    name='AN TU POS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon='assets/app_icon.ico',
)

updater_analysis = Analysis(
    ['updater_runner.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PySide6'],
    noarchive=False,
)

updater_pyz = PYZ(updater_analysis.pure, updater_analysis.zipped_data, cipher=block_cipher)

updater_exe = EXE(
    updater_pyz,
    updater_analysis.scripts,
    [],
    exclude_binaries=True,
    name='ANTU Updater',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon='assets/app_icon.ico',
)

coll = COLLECT(
    app_exe,
    updater_exe,
    app_analysis.binaries,
    app_analysis.zipfiles,
    app_analysis.datas,
    updater_analysis.binaries,
    updater_analysis.zipfiles,
    updater_analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AN TU POS',
)
