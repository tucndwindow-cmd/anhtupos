@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo ================================================
echo  AN TU POS - FINAL RELEASE CHECK 3.1.0
echo ================================================

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" tools\final_enterprise_release_gate.py
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    py tools\final_enterprise_release_gate.py
  ) else (
    python tools\final_enterprise_release_gate.py
  )
)

if errorlevel 1 (
  echo [FAIL] Khong du dieu kien phat hanh.
  exit /b 1
)

echo [PASS] Du dieu kien tao bo cai.
exit /b 0
