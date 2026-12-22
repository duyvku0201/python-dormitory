# Kiểm tra nhanh giao diện

- Chỉ phục vụ `frontend` qua HTTP; cấu hình `api-base` trong `index.html` và cho phép nguồn frontend đó trong backend.
- Khi API đang chạy, mở ứng dụng với phiên đã xác thực và khi chưa đăng nhập. Kiểm tra vai trò và trạng thái phiên.
- Dừng API và tải lại. Kiểm tra lỗi kết nối được hiển thị thay vì màn hình trống hoặc thông báo thành công.
- Chạy `tests/api-client.html` từ máy chủ tĩnh và kiểm tra kết quả PASS.
- Kiểm tra thao tác bàn phím, dấu hiệu đang chọn, liên kết bỏ qua và bố cục màn hình hẹp.
- Kiểm tra API được bảo vệ từ chối người không có quyền ngay cả khi thao tác tương ứng bị ẩn trên giao diện.
