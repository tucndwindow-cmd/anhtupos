@echo off
setlocal
where flutter >nul 2>nul
if errorlevel 1 (
  echo [LOI] Chua tim thay Flutter SDK trong PATH.
  echo Cai Flutter va Android Studio, sau do mo lai Command Prompt.
  pause
  exit /b 1
)
if not exist android (
  echo [1/4] Tao cau truc Android...
  flutter create . --platforms=android
  if errorlevel 1 goto :fail
)
echo [PATCH] Them quyen Camera, Internet va cho phep HTTP noi bo...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p='android/app/src/main/AndroidManifest.xml'; $s=Get-Content $p -Raw; if($s -notmatch 'android.permission.CAMERA'){ $s=$s -replace '<manifest', '<manifest`r`n    <uses-permission android:name=\"android.permission.INTERNET\" />`r`n    <uses-permission android:name=\"android.permission.CAMERA\" />' }; if($s -notmatch 'usesCleartextTraffic'){ $s=$s -replace '<application', '<application android:usesCleartextTraffic=\"true\"' }; Set-Content -Path $p -Value $s -Encoding UTF8"
if errorlevel 1 goto :fail
echo [2/4] Tai thu vien...
flutter pub get
if errorlevel 1 goto :fail
echo [3/4] Kiem tra ma nguon...
flutter analyze
if errorlevel 1 goto :fail
echo [4/4] Tao APK release...
flutter build apk --release
if errorlevel 1 goto :fail
echo.
echo [OK] APK: build\app\outputs\flutter-apk\app-release.apk
pause
exit /b 0
:fail
echo [LOI] Khong the tao APK. Xem thong bao ben tren.
pause
exit /b 1
