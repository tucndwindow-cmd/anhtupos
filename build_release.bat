@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PYTHON_EXE="
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"

if not defined PYTHON_EXE (
    where py >nul 2>nul
    if not errorlevel 1 (
        echo Tao moi moi truong ao .venv bang Python Launcher...
        py -3 -m venv .venv
        if errorlevel 1 (
            echo [FAIL] Khong tao duoc .venv bang py -3.
            pause
            exit /b 1
        )
        set "PYTHON_EXE=.venv\Scripts\python.exe"
    )
)

if not defined PYTHON_EXE (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import sys; print(sys.executable)" >nul 2>nul
        if not errorlevel 1 (
            echo Tao moi moi truong ao .venv bang python...
            python -m venv .venv
            if errorlevel 1 (
                echo [FAIL] Khong tao duoc .venv bang python.
                pause
                exit /b 1
            )
            set "PYTHON_EXE=.venv\Scripts\python.exe"
        )
    )
)

if not defined PYTHON_EXE (
    echo [FAIL] May chua co Python that hoac Windows dang tro vao Microsoft Store alias.
    echo Cai Python 3.11 hoac 3.12 tu python.org va chon Add python.exe to PATH.
    echo Sau do dong cua so nay va chay lai build_final_release.bat.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
"%PYTHON_EXE%" -m pip install --upgrade pip
if errorlevel 1 exit /b 1
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
"%PYTHON_EXE%" -c "import cryptography; print('cryptography OK:', cryptography.__version__)"
if errorlevel 1 (
    echo [FAIL] Thieu thu vien cryptography.
    exit /b 1
)

echo ============================================
echo  AN TU POS - Build Final Enterprise Release 3.1.6
echo ============================================

"%PYTHON_EXE%" tools\final_enterprise_release_gate.py || exit /b 1
"%PYTHON_EXE%" tools\data_layout_migration_check.py || exit /b 1
"%PYTHON_EXE%" tools\release_check.py || exit /b 1
"%PYTHON_EXE%" tools\installer_release_check.py || exit /b 1

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if not exist release mkdir release

"%PYTHON_EXE%" -m PyInstaller --clean --noconfirm ANTU_POS.spec || exit /b 1
if not exist "dist\AN TU POS\AN TU POS.exe" (
    echo LOI: Khong tim thay file EXE sau khi build.
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\AN TU POS\*' -DestinationPath 'release\ANTU_POS_Professional_v3.1.6_Update.zip' -Force" || exit /b 1
"%PYTHON_EXE%" tools\make_release_manifest.py "release\ANTU_POS_Professional_v3.1.6_Update.zip" "release\latest_v3.1.6.json" || exit /b 1
echo.
echo De tao thu muc upload production, chay:
echo python tools\prepare_update_server_release.py --package release\ANTU_POS_Professional_v3.1.6_Update.zip --base-url https://updates.tenmiencuaban.vn/antu-pos/stable/

echo Build thanh cong:
echo  - EXE: dist\AN TU POS\AN TU POS.exe
echo  - ZIP update: release\ANTU_POS_Professional_v3.1.6_Update.zip
echo  - Manifest: release\latest_v3.1.6.json
exit /b 0
