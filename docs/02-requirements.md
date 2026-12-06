# 02. Requirements Specification

## 1. Functional Requirements

| ID | Yêu cầu MVP |
|---|---|
| FR-01 | Sinh viên tự tạo tài khoản bằng email/mật khẩu; tài khoản hoạt động ngay, role mặc định Student. |
| FR-02 | Hồ sơ gồm `student_code`, `cccd`, `full_name`, `date_of_birth`, `gender`, `phone_number`, `address`, `faculty`, `class_name`, `academic_year`; email, student_code, CCCD duy nhất. Không xác minh giấy tờ ngoài hệ thống. |
| FR-03 | Chỉ Administrator gán role Dormitory Manager. Student chỉ tự sửa phone/address. Quên mật khẩu ngoài MVP. |
| FR-04 | CRUD sinh viên, khu, tầng, phòng; tìm kiếm/lọc; soft delete/restore theo điều kiện. |
| FR-05 | Khu > tầng > phòng; phòng sức chứa 4/6/8; giới tính được gán theo khu/tầng/phòng; không ở ghép khác giới. Trạng thái AVAILABLE/FULL tính từ sức chứa; Manager có thể đặt MAINTENANCE. |
| FR-06 | Manager tạo kỳ và chọn ngày bắt đầu/kết thúc; sinh viên có thể đăng ký bất cứ lúc nào trong kỳ đang diễn ra nếu còn phòng phù hợp. |
| FR-07 | Đơn dùng trạng thái PENDING, UNDER_REVIEW, APPROVED, REJECTED, CANCELLED. Từ chối bắt buộc lý do. Một đơn nội trú hiệu lực mỗi sinh viên/kỳ; sau REJECTED/CANCELLED có thể gửi lại. |
| FR-08 | Manager xét duyệt và phân phòng. Ưu tiên khu phù hợp giới tính, rồi tầng, cuối cùng phòng; sức chứa khác nguyện vọng được phép nếu cùng giới tính, không cần Student xác nhận. Không có phòng hợp lệ thì REJECTED có lý do. |
| FR-09 | Khi duyệt, phòng được giữ chỗ và tính vào sức chứa; hợp đồng bắt đầu ngày duyệt; invoice đầu kỳ tạo cùng transaction. Student thanh toán đủ trước khi nhận phòng. Sau 7 ngày chưa trả, Manager xác nhận hủy hợp đồng và đơn; phòng mới được giải phóng. |
| FR-10 | Student gửi yêu cầu chuyển phòng; Manager duyệt; chuyển và cập nhật hợp đồng có hiệu lực ngay; không cần cùng sức chứa nhưng phải cùng giới tính và còn chỗ. Chênh lệch phần tiền phòng tính prorata theo ngày còn lại. |
| FR-11 | Trả phòng sớm phải thực hiện trực tiếp; Manager xác nhận ngày kết thúc. Hết hạn hợp đồng cũng cần Manager xác nhận. Vi phạm cần lý do và ngày hiệu lực. |
| FR-12 | Giá phòng chung theo phòng/kỳ, chia theo sức chứa tối đa; nước cố định mỗi sinh viên/kỳ, mọi phòng cùng mức. Tiền phòng/nước/phí đầu kỳ thu đủ một lần. Các mức này giữ nguyên trong kỳ. |
| FR-13 | Điện tính theo room/month: `(chỉ số cuối - chỉ số đầu) × đơn giá/kWh`. Đơn giá cố định trong tháng; giá mới chỉ từ tháng sau. Một sinh viên đại diện nộp cả hóa đơn phòng; hệ thống không theo dõi chia tiền cá nhân. |
| FR-14 | Dormitory Manager tạo/ghi nhận hóa đơn và thanh toán; lưu ngày thanh toán, không lưu phương thức. Không partial payment. Hạn thanh toán do Manager đặt. |
| FR-15 | Hóa đơn điện phòng quá hạn cảnh báo/hạn chế đăng ký kỳ sau cho mọi sinh viên cư trú trong tháng đó. Manager xác nhận gỡ hạn chế sau khi thanh toán. |
| FR-16 | Hoàn tiền phòng khi trả sớm: `tiền phòng đã thu × ngày còn lại / số ngày từ ngày duyệt đến ngày kết thúc kỳ`. Nước/phí đầu kỳ không hoàn; điện chốt theo chỉ số lúc trả. |
| FR-16a | Ghi nhận khoản thu thêm/hoàn do chuyển phòng hoặc trả sớm bằng điều chỉnh có lý do và trạng thái xử lý; không sửa/xóa payment event cũ. |
| FR-17 | Sự cố: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Admin/Manager xử lý; Student có thể đóng phản ánh của mình. CLOSED không mở lại; tái diễn gửi phản ánh mới. |
| FR-18 | Admin/Manager tạo thông báo toàn sinh viên. Hai role này xem dashboard: SV có hợp đồng hiệu lực hoặc đang giữ chỗ; tỷ lệ lấp đầy tính cả chỗ giữ trên sức chứa phòng hoạt động, loại phòng bảo trì; phòng trống là phòng còn sức chứa; thanh toán nhóm PAID/UNPAID/OVERDUE; tổng đã thu lọc theo ngày thanh toán. |
| FR-19 | Version snapshots cho Student profile, Room, Application, Contract, Invoice; event/audit cho payment và đổi trạng thái incident. Xem history/restore bởi Admin/Manager; Student chỉ current own data. |
| FR-20 | Soft delete/restore cho tài khoản, sinh viên, khu, tầng, phòng. Giao dịch giữ trạng thái nghiệp vụ và không soft delete. |
| FR-21 | Transaction nguyên tử, audit không sửa/xóa, optimistic lock stale update trả conflict và yêu cầu tải lại. |

## 2. Non-functional Requirements

- **Bảo mật:** password hash, HTTPS, server-side role/ownership checks, CSRF khi cookie auth, CORS allowlist, secrets chỉ backend.
- **Riêng tư:** Student chỉ đọc dữ liệu của mình; tránh ghi CCCD đầy đủ/password/token vào logs.
- **Toàn vẹn:** foreign keys, unique/check constraints, không hard delete lịch sử nghiệp vụ.
- **Nhất quán lịch sử:** current row, snapshot (nếu có) và audit cùng transaction.
- **Đồng thời:** cập nhật yêu cầu `expected_version`; conflict trả HTTP 409.
- **Khả bảo trì:** modular Flask API, SQLAlchemy/Alembic; frontend JS/Bootstrap riêng, không Node.js.
- **Kiểm thử:** service/API/DB acceptance cho phân quyền, transaction, restore, billing, concurrency.
- **Hiệu năng đồ án:** phân trang list; index filter; target <2s trên bộ dữ liệu demo, được xác nhận bằng QA.

## 3. Nâng cao, không thuộc MVP

So sánh version trực quan; sơ đồ phòng; đề xuất tự động; cổng thanh toán; xuất Excel/PDF; dashboard phân tích nâng cao; email tự động; phân quyền chi tiết; backup/PITR tự động nâng cao.

## 4. Tiêu chí nghiệm thu / test cases yêu cầu

1. Tài khoản mới là Student active; duplicate email/student_code/CCCD bị từ chối.
2. Student sửa được phone/address, không sửa CCCD/role; không đọc được hồ sơ người khác.
3. Chỉ có một đơn active/student/kỳ; rejected/cancelled cho phép đăng ký lại.
4. Duyệt tạo contract, invoice, reservation, snapshot/audit trong một transaction; lỗi audit rollback toàn bộ.
5. Phân phòng đúng giới tính; room reservation tính sức chứa; không tìm được chỗ thì reject có lý do.
6. Sau 7 ngày unpaid, hệ thống yêu cầu Manager xác nhận hủy; không tự hủy trước xác nhận.
7. Chuyển phòng chưa duyệt không đổi hợp đồng; duyệt cập nhật hai assignment và adjustment prorata nguyên tử.
8. Hoàn tiền dùng ngày duyệt; không hoàn nước/phí; điện chốt công tơ.
9. Electric amount đúng delta × tariff; tháng chỉ một tariff; một invoice/room/month.
10. Nợ điện áp dụng cho mọi cư dân room/month; Manager xác nhận mới gỡ restriction.
11. Incident transition hợp lệ; CLOSED không reopen; Student chỉ đóng incident của mình.
12. Chỉ Admin xem audit; Admin/Manager xem và restore version; Student chỉ current own data.
13. Restore bị chặn nếu trùng mã, parent inactive hoặc capacity/reference không hợp lệ.
14. Stale version nhận 409, không đổi current row/audit; successful update tạo đúng một version và event.
15. Dashboard số sinh viên (hợp đồng hiệu lực/giữ chỗ), lấp đầy (cả reservation, không gồm bảo trì), phòng còn chỗ, PAID/UNPAID/OVERDUE và tổng đã thu theo `paid_at` khớp dữ liệu fixture.

## 5. Quyết định còn chờ phê duyệt

Xem checklist trong [Full Design Draft](superpowers/specs/2026-12-06-dormitory-management-design.md), gồm diễn giải ưu tiên giới tính khi nhãn khu/tầng/phòng xung đột, quy tắc restore hóa đơn đã thanh toán và mục tiêu backup/RPO/RTO.
