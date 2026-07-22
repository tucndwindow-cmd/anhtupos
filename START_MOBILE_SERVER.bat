@echo off
cd /d "%~dp0"
python -m mobile_server.run_server
if errorlevel 1 (
 echo.
 echo Loi khoi dong. Hay chay: pip install -r requirements.txt
 pause
)
