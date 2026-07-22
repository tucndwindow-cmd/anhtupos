ANTU POS Professional V2 - Module 32

Module 32 tiếp tục từ Module 31 và tập trung hoàn thiện thao tác thanh toán bán hàng thực tế.

Đã làm:
- Nâng version lên 2.0.32.
- Cải thiện hộp thanh toán: tiền hàng, giảm giá, phải thu, khách đưa, tiền thối rõ hơn.
- Thêm nút nhập nhanh tiền khách đưa: Đủ tiền, 100k, 200k, 500k.
- Không cho giảm giá lớn hơn tổng tiền hàng.
- Không cho thanh toán tiền mặt khi khách đưa thiếu.
- Lưu thêm original_amount, discount_amount, paid_amount, change_amount vào hóa đơn.
- In hóa đơn và chi tiết hóa đơn hiển thị thêm giảm giá, phải thu, khách đưa, tiền thối.
- Migration an toàn: chỉ thêm cột, không xóa dữ liệu cũ.

Dữ liệu bán hàng, license, backup vẫn nằm trong AppData và không bị ghi đè khi cập nhật.
