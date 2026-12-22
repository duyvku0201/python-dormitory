# Nghiệm thu tổng quan và lịch sử

- Đối chiếu số sinh viên, chỗ đã dùng, phòng còn chỗ và phòng bảo trì với dữ liệu giả lập. Đối chiếu nhóm thanh toán và doanh thu theo khoảng ngày với phản hồi API.
- Kiểm tra bộ lọc ngày và các trạng thái đang tải, trống và lỗi; sinh viên không được truy cập bảng tổng quan quản lý.
- Tìm lịch sử phiên bản theo loại và ID bản ghi, xem ảnh chụp rồi khôi phục phiên bản trước với xác nhận và lý do. Kiểm tra phiên bản mới xuất hiện và cập nhật phiên bản cũ yêu cầu tải lại.
- Kiểm tra sự kiện thanh toán được giữ nguyên và việc khôi phục hóa đơn đã thanh toán không thể đổi trạng thái hoặc số tiền đã quyết toán.
- Từ chối khôi phục phòng nếu sức chứa thấp hơn số người hiện ở và từ chối đưa giao dịch về trạng thái bỏ qua quy trình nghiệp vụ.
- Người quản lý không được truy cập trang kiểm toán; quản trị viên có thể lọc và xem sự kiện kiểm toán.
- Chạy `tests/dashboard-history.html` từ máy chủ tĩnh của frontend.
