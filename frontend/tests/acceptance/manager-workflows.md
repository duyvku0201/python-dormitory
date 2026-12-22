# Nghiệm thu quy trình quản lý

- Xét yêu cầu chuyển phòng đang chờ với phiên bản hợp đồng hiện tại; duyệt hoặc từ chối kèm lý do và kiểm tra phòng cùng khoản điều chỉnh do máy chủ trả về.
- Xác nhận trả phòng sớm và chấm dứt hợp đồng với ngày và lý do; kiểm tra máy chủ chỉ cho xác nhận hủy chưa thanh toán sau bảy ngày.
- Ghi chỉ số điện phòng và kiểm tra hóa đơn dùng giá do máy chủ tính. Ghi nhận ngày thanh toán đủ và gỡ hạn chế đủ điều kiện.
- Tạo thủ công hóa đơn ROOM_RENT, WATER, FEE hoặc ELECTRICITY cho sinh viên hoặc phòng, kèm kỳ và hạn thanh toán; kiểm tra điều chỉnh thu thêm/hoàn tiền và vô hiệu hóa có kiểm tra phiên bản cũ.
- Với vai trò sinh viên, gửi và đóng sự cố; với vai trò quản lý, chuyển trạng thái và xem lịch sử.
- Với vai trò quản lý, tạo và công bố thông báo; kiểm tra sinh viên xem và đánh dấu đã đọc nhưng không thể sửa.
- Chạy `tests/manager-workflows.html` từ máy chủ tĩnh của frontend.
