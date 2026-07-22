#!/bin/bash
set -e
cd "$(dirname "$0")"

if ! command -v flutter >/dev/null 2>&1; then
  echo "[LOI] Chua tim thay Flutter SDK. Cai Flutter cho macOS truoc."
  exit 1
fi
if ! command -v xcodebuild >/dev/null 2>&1; then
  echo "[LOI] Chua tim thay Xcode. Cai Xcode tu App Store va mo Xcode it nhat mot lan."
  exit 1
fi

if [ ! -d ios ]; then
  echo "[1/6] Tao cau truc iOS..."
  flutter create . --platforms=ios --org com.antu
fi

echo "[2/6] Cap nhat Info.plist cho Camera va mang noi bo..."
python3 ios_patch.py

echo "[3/6] Tai thu vien Flutter..."
flutter pub get

echo "[4/6] Cai CocoaPods..."
cd ios
if command -v pod >/dev/null 2>&1; then
  pod install
else
  echo "[CANH BAO] Chua co CocoaPods. Chay: sudo gem install cocoapods"
  exit 1
fi
cd ..

echo "[5/6] Kiem tra ma nguon..."
flutter analyze

echo "[6/6] Mo Xcode de chon Team, Bundle Identifier va iPhone..."
open ios/Runner.xcworkspace

echo
printf '%s\n' "[OK] Trong Xcode: Signing & Capabilities -> chon Team -> chon iPhone -> Run." 
