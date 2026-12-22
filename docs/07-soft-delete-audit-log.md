# 07. Thiết kế xóa mềm và nhật ký kiểm toán

## 1. Khái niệm

Xóa mềm đánh dấu bản ghi tái sử dụng/dữ liệu chủ là không khả dụng mà không xóa dòng. Trạng thái nghiệp vụ thể hiện vòng đời của đơn, hợp đồng, hóa đơn, phản ánh hoặc thông báo. Nhật ký kiểm toán là bản ghi hành động được bảo vệ, chỉ ghi thêm; không phải thùng rác hay trạng thái hiện tại.

## 2. Phạm vi xóa mềm

Thùng rác dùng cho tài khoản người dùng, hồ sơ sinh viên, khu, tầng và phòng. Đơn, hợp đồng, hóa đơn, thanh toán và phản ánh không bị xóa mềm; sai sót được xử lý bằng từ chối/hủy/chấm dứt/hủy hóa đơn/điều chỉnh kèm lý do và kiểm toán. Thông báo dùng trạng thái DRAFT/PUBLISHED/ARCHIVED.

Các cột xóa mềm: `is_deleted BOOLEAN NOT NULL DEFAULT FALSE`, `deleted_at TIMESTAMPTZ NULL`, `deleted_by UUID NULL`. Với dòng đã xóa, cả hai trường siêu dữ liệu đều bắt buộc. Xóa mềm/khôi phục cũng ghi kiểm toán; Sinh viên/Room còn tạo phiên bản JSONB.

## 3. Ràng buộc nghiệp vụ

- Không thể xóa mềm Sinh viên có hợp đồng đang hiệu lực hoặc chờ thanh toán; trước tiên phải chuyển phòng/trả phòng/chấm dứt.
- Không thể xóa mềm Room có người ở/chỗ đặt trước hoặc hợp đồng đang hiệu lực; trước tiên phải chuyển phòng/trả phòng.
- Không thể xóa mềm Zone/Floor khi còn phòng đang hoạt động bên dưới.
- Định danh duy nhất vẫn được dành riêng khi đã xóa; không tái sử dụng mã sinh viên/phòng. Khôi phục kiểm tra tính duy nhất, đối tượng cha đang hoạt động, sức chứa phòng, tham chiếu và trạng thái nghiệp vụ hiện tại. Nếu kiểm tra thất bại, chặn khôi phục và trả chi tiết xung đột.
- Khóa ngoại dùng RESTRICT; không xóa dây chuyền bản ghi hoặc ảnh chụp.
- Khôi phục là một giao dịch, ghi đảo trạng thái xóa, người thực hiện/thời gian, lý do, ảnh chụp mới nếu thuộc phạm vi và kiểm toán.

## 4. Schema sự kiện kiểm toán

Các trường bắt buộc: `id`, `actor_id` (có thể null với hệ thống), `action`, `entity_type/table`, `record_id`, `previous_version`, `new_version`, `occurred_at`, `reason`, `change_details` JSONB, `request_id`. Chỉ lưu các trường cần thiết/đã che; không lưu mật khẩu/bí mật phiên hoặc CCCD chưa che khi không cần thiết.

Ví dụ: `APPLICATION_APPROVED`, `CONTRACT_CANCELLED_UNPAID`, `ROOM_SOFT_DELETED`, `ROOM_RESTORED`, `VERSION_RESTORED`, `PAYMENT_RECORDED`, `RESTRICTION_RELEASED`, `INCIDENT_TRANSITIONED`.

## 5. Bảo vệ và vai trò

- Hành động của mọi vai trò có thể tạo sự kiện kiểm toán qua service backend.
- Chỉ Quản trị viên được truy vấn/đọc sự kiện kiểm toán.
- Không có API cập nhật/xóa sự kiện kiểm toán; vai trò DB của ứng dụng không nên cung cấp đường ghi/sửa kiểm toán tổng quát.
- Việc thêm kiểm toán diễn ra trong cùng giao dịch với thay đổi nghiệp vụ; nếu thất bại thì hoàn tác thay đổi.
- Lưu ai, việc gì, khi nào, tại sao và tham chiếu trước/sau; chỉ dùng chi tiết thay đổi theo trường khi phù hợp.

## 6. Yêu cầu UX/API cho thùng rác và khôi phục

Quản trị viên và người quản lý có thể duyệt bản ghi đã xóa trong phạm vi của mình. Người quản lý được khôi phục dữ liệu vận hành ký túc xá; sinh viên không được duyệt thùng rác hoặc khôi phục. Lệnh khôi phục kiểm tra lại các ràng buộc nghiệp vụ; không bao giờ ghi đè lịch sử phiên bản. Bản ghi đã xóa bị loại khỏi tìm kiếm và bảng tổng quan thông thường trừ khi yêu cầu chế độ xem thùng rác dành riêng cho quản trị viên hoặc người quản lý.
