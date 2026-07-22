@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m mobile_server.show_connection
) else (
  py -3 -m mobile_server.show_connection
)
pause
