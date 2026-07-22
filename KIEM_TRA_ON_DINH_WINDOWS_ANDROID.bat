@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo [LOI] Khong tim thay Python Launcher. Hay cai Python 3.10 tro len.
  pause
  exit /b 1
)
py -3 stability_check.py
set RC=%ERRORLEVEL%
echo.
if "%RC%"=="0" (
  echo [OK] Desktop, database va Mobile Server dat kiem tra nen tang.
) else (
  echo [FAIL] Co hang muc chua dat. Xem STABILITY_REPORT.json.
)
pause
exit /b %RC%
