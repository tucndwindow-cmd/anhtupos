@echo off
fltmc >nul 2>&1 || (
  echo Dang yeu cau quyen Administrator...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
netsh advfirewall firewall delete rule name="ANTU POS Mobile API" >nul 2>&1
netsh advfirewall firewall add rule name="ANTU POS Mobile API" dir=in action=allow protocol=TCP localport=8765 profile=private
netsh advfirewall firewall show rule name="ANTU POS Mobile API"
echo.
echo Da mo cong TCP 8765 cho mang Private.
pause
