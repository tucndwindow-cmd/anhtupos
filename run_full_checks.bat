@echo off
cd /d "%~dp0"

echo ============================================
echo  AN TU POS 2.3.0 - PRODUCTION RELEASE GATE
echo ============================================

if not exist .venv (
    py -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

python tools\rc1_full_system_audit.py
if errorlevel 1 goto FAIL

echo.
echo === ALL CHECKS PASS ===
echo Production Release Gate PASS - co the build artifact
pause
exit /b 0

:FAIL
echo.
echo === CHECK FAILED ===
echo Hay chup man hinh loi hoac gui file log cho ky thuat.
pause
exit /b 1

