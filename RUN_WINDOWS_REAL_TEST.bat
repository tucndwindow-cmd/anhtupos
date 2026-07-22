@echo off
setlocal
cd /d "%~dp0"
echo ==================================================
echo AN TU POS - MODULE 91 WINDOWS REAL TEST
echo ==================================================
echo.
echo Neu da build installer, keo file Setup EXE vao cua so nay
echo hoac chay:
echo powershell -ExecutionPolicy Bypass -File tools\windows_real_test.ps1 -Installer "DUONG_DAN_SETUP.exe"
echo.
powershell -ExecutionPolicy Bypass -File tools\windows_real_test.ps1
echo.
pause
