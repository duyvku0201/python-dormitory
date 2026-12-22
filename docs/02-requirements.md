# 02. Đặc tả yêu cầu

## 1. Yêu cầu chức năng

| ID | Yêu cầu MVP |
|---|---|
| FR-01 | Sinh viên tự tạo tài khoản bằng email/mật khẩu; tài khoản hoạt động ngay, vai trò mặc định là sinh viên (Student). |
| FR-02 | Hồ sơ gồm `student_code`, `cccd`, `full_name`, `date_of_birth`, `gender`, `phone_number`, `address`, `faculty`, `class_name`, `academic_year`; email, student_code, CCCD duy nhất. Không xác minh giấy tờ ngoài hệ thống. |
| FR-03 | Chỉ quản trị viên (Administrator) gán vai trò người quản lý ký túc xá (Dormitory Manager). Sinh viên chỉ tự sửa số điện thoại/địa chỉ. Quên mật khẩu ngoài MVP. |
| FR-04 | CRUD sinh viên, khu, tầng, phòng; tìm kiếm/lọc; xóa mềm/khôi phục theo điều kiện. |
| FR-05 | Khu > tầng > phòng; phòng sức chứa 4/6/8; giới tính được gán theo khu/tầng/phòng; không ở ghép khác giới. Trạng thái AVAILABLE/FULL tính từ sức chứa; người quản lý có thể đặt MAINTENANCE. |
| FR-06 | Người quản lý tạo kỳ và chọn ngày bắt đầu/kết thúc; sinh viên có thể đăng ký bất cứ lúc nào trong kỳ đang diễn ra nếu còn phòng phù hợp. |
| FR-07 | Đơn dùng trạng thái PENDING, UNDER_REVIEW, APPROVED, REJECTED, CANCELLED. Từ chối bắt buộc lý do. Một đơn nội trú hiệu lực mỗi sinh viên/kỳ; sau REJECTED/CANCELLED có thể gửi lại. |
| FR-08 | Người quản lý xét duyệt và phân phòng. Ưu tiên khu phù hợp giới tính, rồi tầng, cuối cùng phòng; sức chứa khác nguyện vọng được phép nếu cùng giới tính, không cần sinh viên xác nhận. Không có phòng hợp lệ thì REJECTED có lý do. |
| FR-09 | Khi duyệt, phòng được giữ chỗ và tính vào sức chứa; hợp đồng bắt đầu ngày duyệt; hóa đơn đầu kỳ tạo cùng giao dịch. Sinh viên thanh toán đủ trước khi nhận phòng. Sau 7 ngày chưa trả, người quản lý xác nhận hủy hợp đồng và đơn; phòng mới được giải phóng. |
| FR-10 | Sinh viên gửi yêu cầu chuyển phòng; người quản lý duyệt; chuyển và cập nhật hợp đồng có hiệu lực ngay; không cần cùng sức chứa nhưng phải cùng giới tính và còn chỗ. Chênh lệch phần tiền phòng tính theo tỷ lệ ngày còn lại. |
| FR-11 | Trả phòng sớm phải thực hiện trực tiếp; người quản lý xác nhận ngày kết thúc. Hết hạn hợp đồng cũng cần người quản lý xác nhận. Vi phạm cần lý do và ngày hiệu lực. |
| FR-12 | Giá phòng chung theo phòng/kỳ, chia theo sức chứa tối đa; nước cố định mỗi sinh viên/kỳ, mọi phòng cùng mức. Tiền phòng/nước/phí đầu kỳ thu đủ một lần. Các mức này giữ nguyên trong kỳ. |
| FR-13 | Điện tính theo phòng/tháng: `(chỉ số cuối - chỉ số đầu) × đơn giá/kWh`. Đơn giá cố định trong tháng; giá mới chỉ từ tháng sau. Một sinh viên đại diện nộp cả hóa đơn phòng; hệ thống không theo dõi chia tiền cá nhân. |
| FR-14 | Người quản lý ký túc xá tạo/ghi nhận hóa đơn và thanh toán; lưu ngày thanh toán, không lưu phương thức. Không thanh toán một phần. Hạn thanh toán do người quản lý đặt. |
| FR-15 | Hóa đơn điện phòng quá hạn cảnh báo/hạn chế đăng ký kỳ sau cho mọi sinh viên cư trú trong tháng đó. Người quản lý xác nhận gỡ hạn chế sau khi thanh toán. |
| FR-16 | Hoàn tiền phòng khi trả sớm: `tiền phòng đã thu × ngày còn lại / số ngày từ ngày duyệt đến ngày kết thúc kỳ`. Nước/phí đầu kỳ không hoàn; điện chốt theo chỉ số lúc trả. |
| FR-16a | Ghi nhận khoản thu thêm/hoàn do chuyển phòng hoặc trả sớm bằng điều chỉnh có lý do và trạng thái xử lý; không sửa/xóa sự kiện thanh toán cũ. |
| FR-17 | Sự cố: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Quản trị viên/người quản lý xử lý; sinh viên có thể đóng phản ánh của mình. CLOSED không mở lại; tái diễn gửi phản ánh mới. |
| FR-18 | Quản trị viên/người quản lý tạo thông báo toàn sinh viên. Hai vai trò này xem bảng tổng quan: SV có hợp đồng hiệu lực hoặc đang giữ chỗ; tỷ lệ lấp đầy tính cả chỗ giữ trên sức chứa phòng hoạt động, loại phòng bảo trì; phòng trống là phòng còn sức chứa; thanh toán nhóm PAID/UNPAID/OVERDUE; tổng đã thu lọc theo ngày thanh toán. |
| FR-19 | Bản chụp phiên bản cho hồ sơ sinh viên (Student), phòng (Room), đơn (Application), hợp đồng (Contract), hóa đơn (Invoice); sự kiện/kiểm toán cho thanh toán và đổi trạng thái phản ánh. Quản trị viên/người quản lý xem lịch sử/khôi phục; sinh viên chỉ xem dữ liệu hiện tại của mình. |
| FR-20 | Xóa mềm/khôi phục cho tài khoản, sinh viên, khu, tầng, phòng. Giao dịch giữ trạng thái nghiệp vụ và không xóa mềm. |
| FR-21 | Giao dịch nguyên tử, kiểm toán không sửa/xóa, khóa lạc quan trả xung đột khi cập nhật phiên bản cũ và yêu cầu tải lại. |

## 2. Yêu cầu phi chức năng

- **Bảo mật:** hash mật khẩu, HTTPS, kiểm tra vai trò/quyền sở hữu phía server, CSRF khi xác thực bằng cookie, danh sách CORS cho phép, bí mật chỉ ở backend.
- **Riêng tư:** Sinh viên chỉ đọc dữ liệu của mình; tránh ghi CCCD đầy đủ/mật khẩu/token vào log.
- **Toàn vẹn:** khóa ngoại, ràng buộc duy nhất/kiểm tra, không xóa cứng lịch sử nghiệp vụ.
- **Nhất quán lịch sử:** dòng hiện tại, bản chụp (nếu có) và kiểm toán cùng giao dịch.
- **Đồng thời:** cập nhật yêu cầu `expected_version`; xung đột trả HTTP 409.
- **Khả bảo trì:** Flask API theo module, SQLAlchemy/Alembic; frontend JS/Bootstrap riêng, không Node.js.
- **Kiểm thử:** nghiệm thu service/API/DB cho phân quyền, giao dịch, khôi phục, hóa đơn, xử lý đồng thời.
- **Hiệu năng đồ án:** phân trang danh sách; đánh chỉ mục bộ lọc; mục tiêu <2s trên bộ dữ liệu demo, được xác nhận bằng QA.

## 3. Nâng cao, không thuộc MVP

So sánh phiên bản trực quan; sơ đồ phòng; đề xuất tự động; cổng thanh toán; xuất Excel/PDF; bảng tổng quan phân tích nâng cao; email tự động; phân quyền chi tiết; sao lưu/PITR tự động nâng cao.

## 4. Tiêu chí nghiệm thu / trường hợp kiểm thử yêu cầu

1. Tài khoản mới thuộc vai trò sinh viên đang hoạt động; email/student_code/CCCD trùng bị từ chối.
2. Sinh viên sửa được số điện thoại/địa chỉ, không sửa CCCD/vai trò; không đọc được hồ sơ người khác.
3. Chỉ có một đơn đang hoạt động/sinh viên/kỳ; đơn bị từ chối/đã hủy cho phép đăng ký lại.
4. Duyệt tạo hợp đồng, hóa đơn, đặt chỗ, bản chụp/kiểm toán trong một giao dịch; lỗi kiểm toán hoàn tác toàn bộ.
5. Phân phòng đúng giới tính; đặt phòng tính vào sức chứa; không tìm được chỗ thì từ chối có lý do.
6. Sau 7 ngày chưa thanh toán, hệ thống yêu cầu người quản lý xác nhận hủy; không tự hủy trước xác nhận.
7. Chuyển phòng chưa duyệt không đổi hợp đồng; duyệt cập nhật hai lượt phân phòng và điều chỉnh theo tỷ lệ một cách nguyên tử.
8. Hoàn tiền dùng ngày duyệt; không hoàn nước/phí; điện chốt công tơ.
9. Tiền điện đúng chênh lệch chỉ số × đơn giá; mỗi tháng chỉ một đơn giá; một hóa đơn/phòng/tháng.
10. Nợ điện áp dụng cho mọi cư dân phòng/tháng; người quản lý xác nhận mới gỡ hạn chế.
11. Chuyển trạng thái phản ánh hợp lệ; CLOSED không mở lại; sinh viên chỉ đóng phản ánh của mình.
12. Chỉ quản trị viên xem kiểm toán; quản trị viên/người quản lý xem và khôi phục phiên bản; sinh viên chỉ xem dữ liệu hiện tại của mình.
13. Khôi phục bị chặn nếu trùng mã, đối tượng cha không hoạt động hoặc sức chứa/tham chiếu không hợp lệ.
14. Phiên bản cũ nhận 409, không đổi dòng hiện tại/kiểm toán; cập nhật thành công tạo đúng một phiên bản và sự kiện.
15. Bảng tổng quan về số sinh viên (hợp đồng hiệu lực/giữ chỗ), lấp đầy (cả chỗ đặt, không gồm bảo trì), phòng còn chỗ, PAID/UNPAID/OVERDUE và tổng đã thu theo `paid_at` khớp dữ liệu dữ liệu kiểm thử.

## 5. Quyết định còn chờ phê duyệt

Xem danh sách kiểm tra trong [bản dự thảo thiết kế đầy đủ](superpowers/specs/2026-12-06-dormitory-management-design.md), gồm diễn giải ưu tiên giới tính khi nhãn khu/tầng/phòng xung đột, quy tắc khôi phục hóa đơn đã thanh toán và mục tiêu sao lưu/RPO/RTO.
