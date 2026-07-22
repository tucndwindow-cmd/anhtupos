@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

for /f "usebackq delims=" %%V in (`powershell -NoProfile -ExecutionPolicy Bypass -Command "$v=(Get-Content -Raw -LiteralPath 'version.json' ^| ConvertFrom-Json).version; if($v){[Console]::Write($v)}"`) do set "APP_VERSION=%%V"
if not defined APP_VERSION (
  echo [FAIL] Khong doc duoc version tu version.json
  pause
  exit /b 1
)

set "SETUP_FILE=%CD%\release\ANTU_POS_Setup_v%APP_VERSION%.exe"

echo ================================================
echo  AN TU POS - BUILD FINAL RELEASE %APP_VERSION%
echo ================================================

call build_installer.bat
if errorlevel 1 (
  echo [FAIL] Qua trinh tao bo cai that bai.
  echo Xem release\installer_build.log de biet nguyen nhan.
  pause
  exit /b 1
)

if not exist "%SETUP_FILE%" (
  echo [FAIL] Khong tim thay %SETUP_FILE%
  echo Gui file release\installer_build.log de kiem tra.
  pause
  exit /b 1
)

for %%S in ("%SETUP_FILE%") do set "SETUP_SIZE=%%~zS"
echo.
echo ================================================
echo  FINAL RELEASE READY
echo  %SETUP_FILE%
echo  Dung luong: !SETUP_SIZE! bytes
echo ================================================
start "" explorer.exe /select,"%SETUP_FILE%"
pause
exit /b 0
