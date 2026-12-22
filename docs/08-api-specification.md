# 08. Đặc tả REST API

## 1. Quy ước

- Đường dẫn cơ sở `/api/v1`; yêu cầu/phản hồi JSON; HTTPS.
- Danh tính người thực hiện được lấy từ phiên xác thực, không bao giờ lấy từ `actor_id` hoặc vai trò do client cung cấp.
- Danh sách hỗ trợ phân trang, sắp xếp ổn định và các tham số lọc.
- Thay đổi tài nguyên có phiên bản yêu cầu `expected_version`; thay đổi dữ liệu quản trị yêu cầu `reason`.
- Định dạng lỗi: `{ "error": { "code": "...", "message": "...", "details": {} } }`.
- `GET /auth/me` trả về người dùng đã xác thực và `csrf_token` của phiên; phản hồi không được lưu cache. Gửi token qua `X-CSRF-Token` khi thực hiện thay đổi có xác thực.
- `POST /auth/register` nhận đối tượng `profile` tùy chọn chứa các trường hồ sơ sinh viên. Nếu được cung cấp, tài khoản và hồ sơ được tạo nguyên tử. `GET /students/me` và `PATCH /students/me` truy cập hồ sơ Sinh viên hiện tại.
- `GET /periods/registration-open` liệt kê các đợt đang nhận đơn của Sinh viên. `GET /contracts` liệt kê hợp đồng của Sinh viên hiện tại hoặc tất cả hợp đồng cho Quản trị viên/Người quản lý; `GET /contracts/{id}/transfer-room-options` liệt kê phòng đích phù hợp cho hợp đồng đang hiệu lực của Sinh viên sở hữu.
- `GET /applications/{id}/room-options` liệt kê phòng đủ điều kiện phân bổ, bao gồm `zone_code`, `floor_code` và `effective_gender_designation` để phân biệt phòng và giải thích chính sách giới tính áp dụng.
- `409` phiên bản cũ/quá sức chứa/đơn đang hoạt động trùng lặp; `422` chuyển trạng thái không hợp lệ; `403` vai trò/quyền sở hữu; `404` tài nguyên không tồn tại hoặc bị ẩn.

## 2. Bảng endpoint

| Phương thức | Endpoint | Mục đích | Quyền |
|---|---|---|---|
| POST | `/auth/register` | Tạo tài khoản/hồ sơ Sinh viên đang hoạt động | Công khai |
| POST | `/auth/login` | Bắt đầu phiên | Công khai |
| POST | `/auth/logout` | Kết thúc phiên | Đã xác thực |
| GET | `/auth/me` | Tài khoản/hồ sơ hiện tại | Đã xác thực |
| PATCH | `/students/me` | Chỉ thay đổi số điện thoại/địa chỉ | Sinh viên |
| GET/POST | `/students` | Tìm kiếm/tạo hồ sơ sinh viên | Quản trị viên/Người quản lý |
| GET/PATCH/DELETE | `/students/{id}` | Xem/cập nhật/xóa mềm | Quản trị viên/Người quản lý |
| GET/POST | `/zones`, `/zones/{id}/floors`, `/floors/{id}/rooms` | Quản lý cơ sở vật chất | Quản trị viên/Người quản lý |
| PATCH/DELETE | `/{entity}/{id}` | Cập nhật/xóa mềm cơ sở vật chất | Quản trị viên/Người quản lý |
| POST | `/periods` | Tạo đợt và biểu giá | Quản trị viên/Người quản lý |
| GET/PATCH | `/periods/{id}` | Xem/cập nhật đợt | Quản trị viên/Người quản lý |
| POST | `/applications` | Nộp đơn cho đợt hiện tại | Sinh viên |
| GET | `/applications` | Sinh viên xem danh sách của mình; Người quản lý/Quản trị viên xem danh sách có lọc | Theo vai trò |
| POST | `/applications/{id}/review` | Chuyển sang UNDER_REVIEW | Quản trị viên/Người quản lý |
| POST | `/applications/{id}/approve` | Phân phòng, tạo hợp đồng/hóa đơn | Quản trị viên/Người quản lý |
| POST | `/applications/{id}/reject` | Từ chối với lý do bắt buộc | Quản trị viên/Người quản lý |
| POST | `/applications/{id}/cancel` | Sinh viên hủy trước khi duyệt | Sinh viên sở hữu |
| POST | `/contracts/{id}/transfer-requests` | Yêu cầu chuyển phòng | Sinh viên sở hữu |
| GET | `/transfer-requests` | Liệt kê yêu cầu chuyển phòng đang chờ hoặc theo bộ lọc | Quản trị viên/Người quản lý |
| POST | `/transfer-requests/{id}/approve` | Chuyển phân phòng/cập nhật hợp đồng | Quản trị viên/Người quản lý |
| POST | `/transfer-requests/{id}/reject` | Từ chối chuyển phòng kèm lý do | Quản trị viên/Người quản lý |
| POST | `/contracts/{id}/confirm-cancel` | Xác nhận hủy do chưa thanh toán sau 7 ngày | Quản trị viên/Người quản lý |
| POST | `/contracts/{id}/checkout` | Xác nhận trả phòng/kết thúc hợp đồng; chỉ số chốt không được thấp hơn chỉ số áp dụng gần nhất | Quản trị viên/Người quản lý |
| POST | `/contracts/{id}/terminate` | Chấm dứt do vi phạm kèm lý do/ngày hiệu lực | Quản trị viên/Người quản lý |
| GET/POST | `/invoices` | Sinh viên đọc hóa đơn của mình; Người quản lý/Quản trị viên tạo/liệt kê | Theo vai trò |
| POST | `/invoices/{id}/record-payment` | Ghi nhận ngày thanh toán đủ | Chỉ Người quản lý |
| POST | `/invoices/{id}/void`, `/adjust` | Điều chỉnh/hủy kèm lý do | Quản trị viên/Người quản lý |
| POST | `/contracts/{id}/financial-adjustments` | Ghi nhận khoản thu/hoàn tiền do trả phòng sớm hoặc chuyển phòng | Quản trị viên/Người quản lý |
| POST | `/financial-adjustments/{id}/settle` | Ghi nhận ngày/trạng thái quyết toán điều chỉnh | Người quản lý |
| POST | `/rooms/{id}/meter-readings` | Ghi chỉ số đầu/cuối tháng | Quản trị viên/Người quản lý |
| POST | `/invoices/{id}/release-restrictions` | Xác nhận gỡ hạn chế sau khi hóa đơn phòng được thanh toán | Người quản lý |
| GET/POST | `/incidents` | Phản ánh của Sinh viên sở hữu; hàng đợi cho quản lý | Theo vai trò |
| POST | `/incidents/{id}/transition` | Cập nhật trạng thái/sự kiện | Quản trị viên/Người quản lý |
| POST | `/incidents/{id}/close` | Đóng phản ánh của mình nếu không còn cần thiết | Sinh viên sở hữu; Quản trị viên/Người quản lý |
| GET/POST | `/announcements` | Đọc tất cả/đăng thông báo chung | Sinh viên đọc; Quản trị viên/Người quản lý ghi |
| POST | `/announcements/{id}/read` | Ghi nhận trạng thái đã đọc | Sinh viên |
| GET | `/dashboard/summary?from=&to=` | Chỉ số sinh viên/phòng/tỷ lệ lấp đầy/doanh thu/thanh toán | Quản trị viên/Người quản lý |
| GET | `/history/{type}/{id}/versions` | Liệt kê ảnh chụp | Quản trị viên/Người quản lý |
| GET | `/history/{type}/{id}/versions/{n}` | Đọc ảnh chụp | Quản trị viên/Người quản lý |
| POST | `/history/{type}/{id}/restore` | Khôi phục ảnh chụp cũ thành phiên bản mới | Quản trị viên/Người quản lý |
| GET | `/audit-events` | Lọc sự kiện kiểm toán | Chỉ Quản trị viên |
| GET | `/trash` | Liệt kê dữ liệu chủ đã xóa đủ điều kiện | Quản trị viên/Người quản lý |
| POST | `/trash/{type}/{id}/restore` | Khôi phục bản ghi đã xóa mềm | Quản trị viên/Người quản lý |

## 3. Quy tắc chuyển trạng thái

- Application: PENDING → UNDER_REVIEW → APPROVED hoặc REJECTED; Sinh viên có thể chuyển PENDING/UNDER_REVIEW thành CANCELLED. Quá hạn thanh toán không tự động hủy; Người quản lý xác nhận CANCELLED.
- Contract: PENDING_PAYMENT → ACTIVE sau khi thanh toán đủ lần đầu; Người quản lý chỉ được xác nhận hủy sau bảy ngày khi ít nhất một hóa đơn ban đầu còn UNPAID/OVERDUE. Hóa đơn chưa thanh toán chuyển thành VOID; hóa đơn PAID và sự kiện thanh toán không thay đổi. Khoản hoàn tiền, nếu có, được xử lý ngoài quy trình hủy này.
- Transfer: PENDING → APPROVED/REJECTED; việc duyệt cập nhật phân phòng/hợp đồng một cách nguyên tử.
- Invoice: UNPAID → PAID sau khi Người quản lý ghi nhận thanh toán đủ; có thể chuyển thành VOID kèm lý do; không hỗ trợ thanh toán một phần.
- Điều kiện giới tính của phòng dùng quy định cụ thể nhất khác null. Đặt chỗ và chuyển phòng không được đưa vào giới tính xung đột với cư dân đang ở phòng; thay đổi quy định xung đột với cư dân sẽ bị từ chối.
- Incident: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED; Sinh viên có thể đóng phản ánh của mình; không mở lại.

## 4. Định nghĩa bảng tổng quan

Các trường bảng tổng quan:

- `student_count`: sinh viên có hợp đồng đang hiệu lực hoặc có chỗ đặt trước, mỗi người chỉ tính một lần.
- `occupancy_rate`: số giường đã ở/đặt trước ÷ tổng sức chứa của phòng đang hoạt động; không tính phòng bảo trì và phòng đã xóa mềm.
- `available_rooms`: phòng còn sức chứa (bao gồm phòng đã có người ở nhưng chưa đầy); `maintenance_rooms` có thể được trả về riêng.
- `payment_status`: số lượng/số tiền hóa đơn theo nhóm PAID, UNPAID, OVERDUE (chưa thanh toán và đã quá hạn).
- `total_collected`: tổng các sự kiện thanh toán đủ có `paid_at` trong khoảng ngày yêu cầu; tổng tiền thực thu, chưa trừ hoàn tiền/điều chỉnh.

## 5. Bảo mật

Chỉ cho phép các origin trong danh sách CORS; dùng CSRF token cho yêu cầu xác thực bằng cookie; kiểm tra quyền/quyền sở hữu trong service backend; truy vấn theo sinh viên giới hạn student_id từ ngữ cảnh xác thực. Không bao giờ trả về bí mật cơ sở dữ liệu hoặc cung cấp endpoint ghi/sửa dữ liệu kiểm toán.
