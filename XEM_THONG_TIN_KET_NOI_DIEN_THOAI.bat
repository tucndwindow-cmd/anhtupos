@echo off
cd /d "%~dp0"
py -m mobile_server.show_connection
if errorlevel 1 python -m mobile_server.show_connection
pause
