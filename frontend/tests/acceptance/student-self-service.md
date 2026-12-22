# Nghiệm thu chức năng tự phục vụ của sinh viên

- Dùng dữ liệu giả lập, đăng ký hoặc đăng nhập với vai trò sinh viên rồi gửi đơn cho kỳ đang mở và sức chứa mong muốn.
- Hủy đơn đang chờ hoặc đang xét; kiểm tra đơn đã duyệt không có thao tác hủy. Kiểm tra xung đột phiên bản cũ và hạn chế đang hiệu lực.
- Sau khi người quản lý duyệt, xem hợp đồng, phòng, hóa đơn và ngày thanh toán đã ghi nhận. Kiểm tra không thể truy cập dữ liệu sinh viên khác qua API.
- Khi hợp đồng có hiệu lực, chọn phòng chuyển đến đủ điều kiện và gửi lý do. Không có thao tác trả phòng hay thanh toán trực tuyến.
- Kiểm tra trạng thái trống, đang tải và lỗi, điều hướng bằng bàn phím và màn hình hẹp.
- Chạy `tests/student-self-service.html` từ máy chủ tĩnh của frontend.
