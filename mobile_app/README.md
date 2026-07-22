# AN TU POS Mobile 0.3.0

Một dự án Flutter dùng chung cho Android và iPhone, kết nối AN TU POS Windows qua Wi-Fi nội bộ.

## Chức năng

Kết nối máy tính, đăng nhập nhân viên, tổng quan, tìm kiếm sản phẩm, quét mã vạch, giỏ hàng, giảm giá, thanh toán và xem hóa đơn. Điện thoại không mở trực tiếp file SQLite.

## Android

Trên Windows, chạy `BUILD_ANDROID.bat`. APK release nằm tại:

`build/app/outputs/flutter-apk/app-release.apk`

## iPhone

Bước tạo và ký ứng dụng iPhone bắt buộc thực hiện trên máy Mac có Xcode. Sao chép cả thư mục `mobile_app` sang máy Mac, mở Terminal tại thư mục này và chạy:

```bash
chmod +x BUILD_IOS.command
./BUILD_IOS.command
```

Script sẽ tạo thư mục iOS, thêm quyền Camera và mạng nội bộ, cài thư viện rồi mở `ios/Runner.xcworkspace`. Trong Xcode chọn `Runner` > `Signing & Capabilities`, chọn Apple Team, đặt Bundle Identifier riêng và nhấn Run.

Bundle Identifier đề xuất: `com.antu.posmobile`

## Kết nối

Máy tính và điện thoại phải chung Wi-Fi. Trên iPhone nhập địa chỉ dạng `http://192.168.1.10:8765` và mã kết nối do AN TU POS Windows tạo. Khi iPhone hỏi quyền **Local Network** và **Camera**, chọn Allow.
