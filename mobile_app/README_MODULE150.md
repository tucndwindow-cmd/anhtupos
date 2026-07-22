# ANTU POS Mobile Module 150

## Ghép nối
1. Desktop đăng nhập và chạy `XEM_QR_KET_NOI_DIEN_THOAI.bat`.
2. Android chọn **Quét QR kết nối**.
3. QR dùng một lần, hiệu lực 5 phút; điện thoại nhận token riêng và tự lưu.

## Tự kết nối lại và đồng bộ
- Ứng dụng kiểm tra máy tính mỗi 5 giây khi đang mở.
- Khi Wi-Fi trở lại, ứng dụng tự nối lại, không phải quét QR lại.
- Dashboard, sản phẩm và hóa đơn tự tải lại khi revision dữ liệu thay đổi.

## Build thương mại
```bat
flutter clean
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```
APK: `build\app\outputs\flutter-apk\app-release.apk`

Desktop giữ nguyên Module147 v3.1.6/PySide6.
