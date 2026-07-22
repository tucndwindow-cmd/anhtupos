@echo off
cd /d "%~dp0"
echo ==== KIEM TRA MOBILE SERVER ====
powershell -NoProfile -Command "try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 4; $r | ConvertTo-Json -Depth 5; exit 0 } catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }"
if errorlevel 1 (
 echo.
 echo Mobile Server chua chay. Hay chay MO_KET_NOI_DIEN_THOAI_MOT_CHAM.bat
) else (
 echo.
 echo May chu noi bo dang hoat dong. Tren dien thoai mo trinh duyet va truy cap dia chi IP hien tren cua so server, them /health.
)
pause
