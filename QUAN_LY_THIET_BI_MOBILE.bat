@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m mobile_server.device_manager
) else (
  py -3 -m mobile_server.device_manager
)
pause
