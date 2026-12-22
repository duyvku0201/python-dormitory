# Chiến lược kiểm thử — MVP quản lý ký túc xá

## Mục đích/phạm vi

Đảm bảo mỗi module MVP có kiểm thử tương ứng, các thay đổi giữ đúng quyền, nghiệp vụ, tính nguyên tử và lịch sử. Đây là kế hoạch; chưa triển khai kiểm thử. Chạy trên PostgreSQL kiểm thử riêng với ràng buộc tương ứng Supabase; không dùng DB sản xuất hoặc dữ liệu cá nhân thật.

## Cấp độ kiểm thử

| Cấp độ | Mục tiêu | Điều kiện đạt |
|---|---|---|
| Đơn vị | Công thức, kiểm tra dữ liệu, quyền và chuyển trạng thái | Giá trị biên đúng; lỗi nghiệp vụ bị từ chối |
| Service/tích hợp | Nhiều model/repository trong giao dịch | Commit đúng; lỗi được kích hoạt khiến hoàn tác toàn phần |
| API | Hợp đồng HTTP/xác thực/tuần tự hóa/lỗi | status/body/quyền sở hữu/expected_version theo đặc tả |
| DB/migration | Ràng buộc, chỉ mục PostgreSQL, Alembic | Nâng cấp từ DB rỗng thành công; DB chặn trạng thái sai |
| Nghiệm thu frontend | Luồng người dùng trên trình duyệt qua API | Luồng vai trò đúng; trạng thái đang tải/lỗi/rỗng/dữ liệu cũ rõ ràng |
| UAT/hồi quy | Hai thành viên kiểm thử theo từng nhóm người dùng | FR-01–FR-20 đạt, không có lỗi blocker/high |

## Môi trường và dữ liệu test

- DB `test` riêng (local PostgreSQL hoặc Supabase project riêng); chạy Alembic trước suite.
- Dữ liệu kiểm thử factory tạo tài khoản/sinh viên/cơ sở vật chất/đợt/hóa đơn bằng dữ liệu tổng hợp; không dùng CCCD, email hay số điện thoại thật.
- Đồng hồ/múi giờ cố định và dọn dẹp giúp kiểm thử độc lập; kiểm thử đồng thời dùng hai kết nối DB thực.
- Kích hoạt lỗi tại ranh giới service; không dùng mock thay thế ngữ nghĩa giao dịch.
- Kiểm quyền qua API kể cả khi UI đã ẩn thao tác.
- Sau Task 02: `cd backend; pytest -q`; kiểm thử mục tiêu `pytest tests/<path>::<test_name> -q`. Migration `flask db upgrade`, `flask db current`, `flask db check` nếu hỗ trợ.

## Ma trận kiểm thử module

| Module | File kiểm thử dự kiến | Tình huống/tiêu chí đạt |
|---|---|---|
| Ứng dụng/cấu hình/lỗi | `tests/test_health.py`, `tests/api/test_error_contract.py` | Factory/cấu hình chạy; lỗi JSON chuẩn; không lộ stack/SQL/bí mật |
| Schema/migration | `tests/db/test_schema_constraints.py` | Nâng cấp từ DB rỗng; FK/check/chỉ mục/duy nhất đúng; vi phạm bị DB chặn |
| Xác thực/RBAC | `tests/api/test_auth.py`, `tests/security/test_authorization.py`, `tests/api/test_role_matrix.py` | Đăng ký sinh viên hoạt động; email chuẩn hóa duy nhất; hash mật khẩu; chỉ quản trị viên nâng quyền; CSRF/CORS; bỏ qua người thực hiện giả mạo |
| Sinh viên/hồ sơ | `tests/services/test_students.py`, `tests/api/test_students_api.py` | Trường bắt buộc, student_code/CCCD duy nhất, tìm kiếm/phân trang, chỉ tự sửa số điện thoại/địa chỉ, quyền sở hữu, che PII, hợp đồng đang hiệu lực chặn xóa |
| Cơ sở vật chất | `tests/services/test_facilities.py`, `tests/api/test_facilities_api.py` | Phân cấp/mã duy nhất; sức chứa; quy tắc giới tính; trạng thái khả dụng tính từ dữ liệu; bảo trì; điều kiện xóa/khôi phục |
| Đợt | `tests/services/test_periods.py`, `tests/api/test_periods_api.py` | Kiểm tra ngày/giá; hạn thanh toán; giá phòng/nước cố định; giá điện hiệu lực tháng sau |
| Đơn/phân phòng | `tests/services/test_applications.py`, `test_room_allocation.py`, `tests/api/test_applications_api.py` | Một đơn đang hoạt động; trạng thái/lý do; cùng giới/ưu tiên; giữa kỳ; cho phép sức chứa khác; từ chối khi hết phòng; tranh chấp không vượt sức chứa |
| Hợp đồng/chuyển phòng/trả phòng | `tests/services/test_contracts.py`, `test_transfers.py`, `test_checkout.py`, `tests/api/test_contracts_api.py` | Bắt đầu ngày duyệt; chỉ chuyển sau duyệt; đổi phòng/điều chỉnh nguyên tử; hoàn tiền theo tỷ lệ; quản lý xác nhận; hủy tường minh ngày thứ 7 |
| Hóa đơn/điện | `tests/services/test_invoices.py`, `test_electricity.py`, `tests/api/test_billing_api.py` | Công thức tiền phòng/sức chứa; nước cố định; chênh lệch công tơ × đơn giá; một hóa đơn phòng/tháng; người ở trùng kỳ kể cả đặt chỗ |
| Thanh toán/hạn chế | `tests/services/test_payments.py`, `test_registration_restrictions.py`, `tests/api/test_payments_api.py` | Chỉ thanh toán đủ; paid_at/sự kiện nguyên tử; từ chối trùng; hạn chế mọi người ở trong tháng; gỡ cần người quản lý |
| Phản ánh | `tests/services/test_incidents.py`, `tests/api/test_incidents_api.py` | Chỉ vòng đời hợp lệ; sự kiện bất biến; sinh viên tự đóng; đóng là trạng thái cuối; quyền sở hữu |
| Thông báo | `tests/services/test_announcements.py`, `tests/api/test_announcements_api.py` | Quản trị viên/người quản lý đăng; sinh viên đọc thông báo đã đăng; trạng thái đọc lặp lại không đổi; không email |
| Phiên bản/kiểm toán/khôi phục | `tests/services/test_versioning.py`, `test_audit.py`, `test_optimistic_locking.py`, `tests/api/test_history_api.py` | Đúng năm thực thể có bản chụp; khôi phục tăng phiên bản; kiểm toán chỉ ghi thêm; phiên bản cũ trả 409 không thay đổi; vai trò; khôi phục hóa đơn đã trả không xóa thanh toán |
| Thùng rác | `tests/services/test_soft_delete_restore.py`, `tests/api/test_trash_api.py` | Chỉ dữ liệu chủ đủ điều kiện; kiểm tra đối tượng con/khóa/cha/sức chứa; khôi phục thất bại giữ trạng thái/lịch sử trước đó |
| Bảng tổng quan | `tests/services/test_dashboard.py`, `tests/api/test_dashboard_api.py` | Số lượng/tỷ lệ lấp đầy/phòng khả dụng/trạng thái thanh toán/tổng thu theo paid_at khớp chính xác dữ liệu kiểm thử; từ chối sinh viên; mục tiêu demo <2s |
| Frontend | `frontend/tests/acceptance/*.md` | Luồng vai trò, lỗi/đang tải/rỗng, CSRF/session, bộ lọc, phiên bản cũ 409, bàn phím/di động; backend vẫn quyết định quyền |
| E2E/phát hành | `tests/integration/test_end_to_end_flows.py`, `test_transaction_boundaries.py`, `frontend/tests/acceptance/regression-checklist.md` | Đăng ký→duyệt→thanh toán→nợ điện/gỡ hạn chế; chuyển/trả phòng; phản ánh; khôi phục; bảng tổng quan; hoàn tác |

## Bất biến quan trọng / kiểm thử lỗi

1. **Duyệt nguyên tử:** ép lỗi hợp đồng/hóa đơn/bản chụp/kiểm toán; không có đơn đã duyệt, đặt chỗ, hóa đơn, phiên bản hoặc kiểm toán dang dở.
2. **Không vượt sức chứa:** hai session tranh chỗ cuối; chỉ một cấp thành công, session kia nhận luồng xung đột/chọn lại/từ chối.
3. **Thanh toán nguyên tử:** sự kiện thanh toán lỗi thì hóa đơn vẫn UNPAID; thử lại hợp lệ một lần.
4. **Khóa lạc quan:** hai lần sửa phiên bản N; lần sau commit N+1, lần còn lại với phiên bản mong đợi N trả 409 và không ghi lịch sử.
5. **An toàn khôi phục:** xung đột đối tượng cha/mã/sức chứa/thanh toán không xóa thanh toán hoặc sửa bản chụp cũ.
6. **Ngày/tiền:** ngày duyệt, biên kỳ/tháng, biểu giá mới, không còn ngày, mẫu số trả phòng sớm, hạn thanh toán so với quá hạn, thời gian trùng tháng.
7. **Phân quyền/riêng tư:** toàn bộ ma trận vai trò/tài nguyên; CCCD được che trong danh sách; bí mật/PII không cần thiết không xuất hiện trong log/kiểm toán.

## Điều kiện phát hành

- Công việc chỉ merge khi kiểm thử mục tiêu và bộ kiểm thử module đạt.
- Migration thử trên DB sạch và được hai người rà soát; không dùng môi trường sản xuất để kiểm thử.
- Mỗi FR-01–FR-20 ánh xạ tới kiểm thử tự động hoặc trường hợp nghiệm thu thủ công.
- Bắt buộc kiểm tra đồng thời, hoàn tác, quyền, thanh toán, phân phòng, khôi phục và các trường hợp biên hóa đơn.
- Trước UAT: bộ kiểm thử backend, nghiệm thu frontend, kiểm tra migration đều đạt. Trước demo: không có lỗi blocker/high; lỗi medium/low còn lại được ghi lại.
- Báo cáo kiểm thử ghi commit, lệnh, kết quả, kiểm thử đã bỏ qua; dùng dữ liệu tổng hợp.
