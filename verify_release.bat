@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo  AN TU POS Module 100 / v2.3.0
echo  KIEM TRA PHAT HANH CUOI CUNG
echo ============================================

if not exist ".venv\Scripts\python.exe" (
    echo LOI: Chua co moi truong build .venv.
    echo Hay chay build_installer.bat truoc.
    exit /b 1
)

set "PY=.venv\Scripts\python.exe"

"%PY%" tools\data_layout_migration_check.py || goto FAIL
"%PY%" tools\release_check.py || goto FAIL
"%PY%" tools\installer_release_check.py || goto FAIL
"%PY%" tools\production_release_check.py || goto FAIL
"%PY%" tools\installer_data_protection_check.py || goto FAIL
"%PY%" tools\windows_install_path_check.py || goto FAIL
"%PY%" tools\brand_icon_check.py || goto FAIL
"%PY%" tools\auth_security_check.py || goto FAIL
"%PY%" tools\backup_restore_hardening_check.py || goto FAIL
"%PY%" tools\commercial_rc_gate.py || goto FAIL
"%PY%" tools\ui_table_regression_check.py || goto FAIL
"%PY%" tools\ui_text_geometry_check.py || goto FAIL

if not exist "release\ANTU_POS_Setup_v2.3.0.exe" (
    echo LOI: Khong tim thay release\ANTU_POS_Setup_v2.3.0.exe
    goto FAIL
)

for %%F in ("release\ANTU_POS_Setup_v2.3.0.exe") do (
    if %%~zF LSS 10000000 (
        echo LOI: Installer co dung luong bat thuong: %%~zF bytes
        goto FAIL
    )
    echo PASS: Installer ton tai, dung luong %%~zF bytes
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$h=(Get-FileHash 'release\ANTU_POS_Setup_v2.3.0.exe' -Algorithm SHA256).Hash; if(-not $h){exit 1}; Write-Host ('PASS: Installer SHA256 ' + $h)" || goto FAIL

echo.
echo === MODULE 100 COMMERCIAL RC GATE PASS ===
echo Co the chay tools\windows_installer_rc_test.ps1 tren may test sach.
exit /b 0

:FAIL
echo.
echo === MODULE 100 COMMERCIAL RC GATE FAILED ===
exit /b 1
