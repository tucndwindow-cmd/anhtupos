@echo off
setlocal
cd /d "%~dp0"
set "OUT=%USERPROFILE%\Desktop\ANTU_POS_SIGNING_BACKUP"
if not exist "%OUT%" mkdir "%OUT%"
where keytool >nul 2>nul || (
  echo KHONG TIM THAY keytool. Hay cai JDK 17 roi chay lai.
  pause
  exit /b 1
)
echo.
echo File khoa se duoc tao tai:
echo %OUT%\antu_pos_release.jks
echo.
echo QUAN TRONG: Hay luu ky mat khau va sao luu file nay o 2 noi an toan.
keytool -genkeypair -v -keystore "%OUT%\antu_pos_release.jks" -alias antu_pos_release -keyalg RSA -keysize 4096 -validity 10000
if errorlevel 1 (
  echo Tao keystore that bai.
  pause
  exit /b 1
)
echo.
echo DA TAO THANH CONG: %OUT%\antu_pos_release.jks
echo KHONG dua file nay len GitHub.
pause
