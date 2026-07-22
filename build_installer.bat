@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

for /f "usebackq delims=" %%V in (`powershell -NoProfile -ExecutionPolicy Bypass -Command "$v=(Get-Content -Raw -LiteralPath 'version.json' ^| ConvertFrom-Json).version; if($v){[Console]::Write($v)}"`) do set "APP_VERSION=%%V"
if not defined APP_VERSION (
    echo [FAIL] Khong doc duoc version tu version.json
    pause
    exit /b 1
)

set "SETUP_NAME=ANTU_POS_Setup_v%APP_VERSION%"
set "SETUP_FILE=%CD%\release\%SETUP_NAME%.exe"
set "BUILD_LOG=%CD%\release\installer_build.log"

echo ============================================
echo  AN TU POS - TAO BO CAI v%APP_VERSION%
echo ============================================

echo [1/4] Build chuong trinh va goi update...
call build_release.bat
if errorlevel 1 (
    echo.
    echo [FAIL] build_release.bat bi loi. Bo cai chua duoc tao.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [FAIL] Khong tim thay .venv\Scripts\python.exe sau khi build release.
    pause
    exit /b 1
)

if not exist "dist\AN TU POS\AN TU POS.exe" (
    echo [FAIL] Khong tim thay dist\AN TU POS\AN TU POS.exe
    pause
    exit /b 1
)

echo [2/4] Tim Inno Setup 6...
set "ISCC="
for %%I in (ISCC.exe) do if not "%%~$PATH:I"=="" set "ISCC=%%~$PATH:I"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if not defined ISCC (
    echo [FAIL] Chua tim thay Inno Setup 6 - ISCC.exe.
    echo Hay cai Inno Setup 6, sau do chay lai build_final_release.bat.
    pause
    exit /b 1
)

echo Inno Setup: %ISCC%

echo [3/4] Kiem tra cau hinh installer...
".venv\Scripts\python.exe" tools\installer_release_check.py
if errorlevel 1 (
    pause
    exit /b 1
)

if not exist "release" mkdir "release"
if exist "%SETUP_FILE%" del /f /q "%SETUP_FILE%"
if exist "%BUILD_LOG%" del /f /q "%BUILD_LOG%"

echo [4/4] Bien dich bo cai...
echo Log: %BUILD_LOG%
"%ISCC%" /O"%CD%\release" /F"%SETUP_NAME%" "installer\ANTU_POS_Setup.iss" > "%BUILD_LOG%" 2>&1
set "ISCC_EXIT=!ERRORLEVEL!"
type "%BUILD_LOG%"

if not "!ISCC_EXIT!"=="0" (
    echo [FAIL] Inno Setup bien dich that bai. Ma loi: !ISCC_EXIT!
    echo Xem file: %BUILD_LOG%
    pause
    exit /b !ISCC_EXIT!
)

if not exist "%SETUP_FILE%" (
    echo [WARN] Khong thay bo cai o thu muc release. Dang tim trong toan bo du an...
    set "FOUND_SETUP="
    for /r "%CD%" %%F in ("%SETUP_NAME%.exe") do (
        if exist "%%~fF" if /I not "%%~fF"=="%SETUP_FILE%" (
            set "FOUND_SETUP=%%~fF"
        )
    )
    if defined FOUND_SETUP (
        echo Tim thay: !FOUND_SETUP!
        copy /y "!FOUND_SETUP!" "%SETUP_FILE%" >nul
    )
)

if not exist "%SETUP_FILE%" (
    echo [FAIL] Inno Setup ket thuc nhung khong tao duoc:
    echo        %SETUP_FILE%
    echo Gui file release\installer_build.log de kiem tra.
    pause
    exit /b 1
)

for %%S in ("%SETUP_FILE%") do set "SETUP_SIZE=%%~zS"
if "!SETUP_SIZE!"=="0" (
    echo [FAIL] File bo cai co dung luong 0 byte.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  TAO BO CAI THANH CONG
echo  %SETUP_FILE%
echo  Dung luong: !SETUP_SIZE! bytes
echo ============================================
start "" explorer.exe /select,"%SETUP_FILE%"
pause
exit /b 0
