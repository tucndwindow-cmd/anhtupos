@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo [LOI] Khong tim thay Python Launcher.
  pause
  exit /b 1
)
py -3 main.py
if errorlevel 1 (
  echo.
  echo AN TU POS da dung do co loi. Kiem tra AppData\Local\AN TU POS\logs.
  pause
)
