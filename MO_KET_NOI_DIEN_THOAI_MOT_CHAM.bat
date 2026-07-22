@echo off
cd /d "%~dp0"
start "ANTU POS Mobile Server" /min cmd /k "py -3 -m mobile_server.run_server || python -m mobile_server.run_server"
timeout /t 3 /nobreak >nul
py -3 -m mobile_server.show_connection || python -m mobile_server.show_connection
