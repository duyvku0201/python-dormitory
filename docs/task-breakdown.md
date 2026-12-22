# Phân rã công việc — MVP

> Đây là cấu trúc triển khai mục tiêu theo ranh giới module đã duyệt. Giữ Flask/Python + frontend JavaScript độc lập. Có thể bổ sung file nhỏ trong cùng module, nhưng không thay ranh giới kiến trúc nếu chưa được duyệt.

## Quy ước

- A: backend/database. B: frontend/QA. Cả hai rà soát hợp đồng dùng chung và migration.
- Thay đổi hành vi theo TDD: viết kiểm thử thất bại, chạy kiểm thử mục tiêu, triển khai tối thiểu, chạy kiểm thử mục tiêu và bộ kiểm thử module, rồi mới merge.
- Kiểm thử backend mục tiêu: `pytest <target> -q`; bộ kiểm thử: `cd backend; pytest -q`. Frontend dùng danh sách nghiệm thu trình duyệt/thủ công phù hợp; không thêm bộ công cụ Node.
- Mỗi migration được A+B rà soát, có ghi chú nâng cấp/hoàn tác. Không sửa migration đã chia sẻ/áp dụng.

## Wave 0 — Nền dự án

**Phụ trách:** A; **Rà soát:** B. **Phụ thuộc:** —

**File:** Tạo `.gitignore`, `.env.example`, `CONTRIBUTING.md`; cập nhật `README.md`, `docs/git-workflow.md`.

**Mục tiêu/kết quả:** Kho mã sạch, có quy định về nhánh, PR, rà soát, thông tin bí mật và dữ liệu mẫu; môi trường cục bộ được cấu hình an toàn.

**Kiểm tra:** `git status --short`; xác nhận `.env`/dump/PII bị ignore; B làm theo hướng dẫn mở PR mẫu.

**Nghiệm thu:** Không có thông tin bí mật; quy trình rà soát và migration rõ ràng; README trỏ đúng hướng dẫn. **Tiếp theo:** Task 02.

### Task 02 — Khung Flask, cấu hình và môi trường kiểm thử
**Phụ trách:** A; **Phối hợp:** A+B. **Phụ thuộc:** 01.

**File:** Tạo `backend/pyproject.toml`, `backend/wsgi.py`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/extensions.py`, `backend/app/api/__init__.py`, `backend/app/api/errors.py`, `backend/tests/conftest.py`, `backend/tests/test_health.py`, `backend/.env.example`; cập nhật `README.md`.

**Mục tiêu/kết quả:** App factory, cấu hình theo môi trường, extension SQLAlchemy/Alembic/test client, cấu trúc lỗi JSON, route kiểm tra sức khỏe; DB kiểm thử cô lập.

**Kiểm tra:** `cd backend; pytest tests/test_health.py -q`; ứng dụng chạy với test/dev; kiểm tra sức khỏe trả 200; lỗi có schema JSON; cấu hình lỗi không in bí mật.

**Nghiệm thu:** Ứng dụng import/chạy được, cấu hình kiểm thử cô lập, frontend không truy cập DB, không Node/Prisma. **Tiếp theo:** Task 03.

## Wave 1 — Schema/migration

### Task 03 — Schema SQLAlchemy và migration cơ sở
**Phụ trách:** A; **Rà soát migration:** B. **Phụ thuộc:** 02.

**File:** Tạo `backend/app/models/{__init__,base,account,student,facility,period,application,contract,invoice,payment,incident,announcement,history}.py`; `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_initial_schema.py`; `backend/tests/db/test_schema_constraints.py`.

**Mục tiêu/kết quả:** Schema theo ERD: tài khoản/sinh viên, khu/tầng/phòng, kỳ/biểu giá, đơn/hợp đồng/room_stays, hóa đơn/thanh toán/điều chỉnh/cư dân/hạn chế, phản ánh/sự kiện, thông báo/lượt đọc, phiên bản/kiểm toán. UUID, FK RESTRICT, chỉ mục check/unique/từng phần, dấu thời gian có múi giờ, Numeric(12,2), JSONB, trường xóa mềm/phiên bản đúng thực thể.

**Kiểm tra:** `flask db upgrade` trên DB kiểm thử rỗng; `flask db current`; `flask db check` nếu hỗ trợ; pytest sức chứa 4/6/8, khóa/đơn đang hoạt động/hóa đơn điện trùng, công tơ, đối tượng hóa đơn XOR, paid_at và phiên bản duy nhất.

**Nghiệm thu:** Nâng cấp tạo schema; chỉ thử hạ cấp trên DB dùng một lần; cả hai rà soát migration; không còn sai lệch schema. **Tiếp theo:** Task 04.

## Wave 2 — Toàn vẹn dữ liệu

### Task 04 — Lõi giao dịch, khóa, phiên bản, kiểm toán, xóa mềm/khôi phục
**Phụ trách:** A; **Cùng rà soát:** B. **Phụ thuộc:** 03.

**File:** Tạo `backend/app/services/{unit_of_work,versioning,audit,soft_delete,restore}.py`, `backend/app/models/mixins.py`, `backend/tests/services/{test_versioning,test_audit,test_soft_delete_restore,test_transactions,test_optimistic_locking}.py`.

**Mục tiêu/kết quả:** Service giao dịch thống nhất; ảnh chụp JSONB đúng 5 thực thể; kiểm toán/sự kiện chỉ ghi thêm; khôi phục tạo phiên bản mới; khôi phục/xóa kiểm tra khóa duy nhất, đối tượng cha, đối tượng con/người ở và trạng thái thanh toán; expected_version cũ gây xung đột.

**Kiểm tra:** pytest kiểm thử service; kích hoạt lỗi thêm ảnh chụp/kiểm toán chứng minh hoàn tác; hai session cùng phiên bản mong đợi chứng minh một commit và một xung đột; khôi phục hóa đơn không xóa thanh toán.

**Nghiệm thu:** Bản hiện tại+ảnh chụp+kiểm toán nguyên tử; ảnh chụp không có bí mật/hash; không có đường cập nhật/xóa kiểm toán/phiên bản. **Tiếp theo:** Tasks 05 và 06.

### Task 05 — Chính sách xác thực, session, vai trò/quyền sở hữu
**Phụ trách:** A; **Rà soát:** B. **Phụ thuộc:** 04.

**File:** Tạo `backend/app/modules/auth/{routes,schemas,service,repository}.py`, `backend/app/security/{passwords,sessions,permissions}.py`, `backend/tests/api/test_auth.py`, `backend/tests/security/test_authorization.py`.

**Mục tiêu/kết quả:** Đăng ký/đăng nhập/đăng xuất/thông tin hiện tại; hash mật khẩu; cấu hình cookie bảo mật/CSRF/CORS; vai trò Sinh viên mặc định; chỉ Quản trị viên nâng quyền Người quản lý; người thực hiện từ session; hàm hỗ trợ RBAC và quyền sở hữu.

**Kiểm tra:** Đăng ký/đăng nhập/đăng xuất, email chuẩn hóa duy nhất, vai trò mặc định/nâng quyền, thông tin xác thực sai, session/CSRF/CORS, ma trận ba vai trò; role/actor_id do client cung cấp không có tác dụng.

**Nghiệm thu:** 401 khi chưa xác thực, ngữ nghĩa quyền 403/404 theo hợp đồng API; Sinh viên không đọc dữ liệu người khác; không đặt lại mật khẩu. **Tiếp theo:** Task 06 và 07/08.

### Task 06 — Hồ sơ Sinh viên, CRUD và tìm kiếm
**Phụ trách:** A; **Chuẩn bị frontend:** B có thể bắt đầu Task 18. **Phụ thuộc:** 05.

**File:** Tạo `backend/app/modules/students/{routes,schemas,service,repository}.py`, `backend/tests/services/test_students.py`, `backend/tests/api/test_students_api.py`.

**Mục tiêu/kết quả:** Hồ sơ đăng ký, Người quản lý/Quản trị viên CRUD/tìm kiếm/lọc, xóa mềm/khôi phục có kiểm tra; Sinh viên chỉ sửa số điện thoại/địa chỉ; ảnh chụp JSON/kiểm toán; che PII trong danh sách.

**Kiểm tra:** Trường bắt buộc, student_code/CCCD trùng, phân trang/tìm kiếm, sửa trường bị cấm/hồ sơ người khác, CRUD admin/manager, chặn xóa khi hợp đồng đang hiệu lực, xung đột khôi phục, phiên bản/kiểm toán.

**Nghiệm thu:** FR-01–03 đạt; CCCD không lộ toàn phần trong list/log. **Song song:** Task 07 và 08.

## Wave 3 — Facility và lưu trú

### Task 07 — Khu/tầng/phòng
**Phụ trách:** A; **Rà soát hợp đồng UI:** B. **Phụ thuộc:** 04, 05.

**File:** Tạo `backend/app/modules/facilities/{routes,schemas,service,repository}.py`, `backend/tests/services/test_facilities.py`, `backend/tests/api/test_facilities_api.py`.

**Mục tiêu/kết quả:** CRUD/tìm kiếm/lọc; quy định giới tính; sức chứa 4/6/8; bảo trì; AVAILABLE/FULL được tính từ dữ liệu; thùng rác/khôi phục; ảnh chụp Room.

**Kiểm tra:** Phân cấp/mã duy nhất kể cả đã xóa; điều kiện giới tính theo quy định khác null cụ thể nhất; trạng thái được tính; loại phòng bảo trì; chặn xóa phòng có người ở/đối tượng cha có con đang hoạt động; xung đột khôi phục.

**Nghiệm thu:** Không vượt sức chứa khi sửa; AVAILABLE/FULL không là trạng thái nguồn độc lập; không phân phòng bảo trì. **Tiếp theo:** Task 09.

### Task 08 — Kỳ lưu trú và biểu phí
**Phụ trách:** A. **Phụ thuộc:** 03–05. **Song song:** Task 07.

**File:** Tạo `backend/app/modules/periods/{routes,schemas,service,repository}.py`, `backend/tests/services/test_periods.py`, `backend/tests/api/test_periods_api.py`.

**Mục tiêu/kết quả:** Người quản lý/Quản trị viên cấu hình ngày kỳ, tổng giá phòng, phí nước cố định/sinh viên, hạn thanh toán, biểu giá điện có hiệu lực theo tháng; đăng ký được khi kỳ đang diễn ra.

**Kiểm tra:** Kiểm tra ngày và giá không âm; một biểu giá/phòng/tháng; biểu giá bắt đầu từ tháng sau; sửa giá phòng/nước không âm thầm đổi hóa đơn đã phát hành.

**Nghiệm thu:** Hạn thanh toán do Người quản lý đặt; giá phòng/nước cố định trong kỳ; cho phép đăng ký giữa kỳ. **Tiếp theo:** Task 09.

### Task 09 — Xét đơn, phân phòng và duyệt nguyên tử
**Phụ trách:** A; **Phối hợp:** B. **Phụ thuộc:** 05–08.

**File:** Tạo `backend/app/modules/applications/{routes,schemas,service,repository,allocation}.py`, `backend/tests/services/{test_applications,test_room_allocation}.py`, `backend/tests/api/test_applications_api.py`.

**Mục tiêu/kết quả:** Trạng thái PENDING/UNDER_REVIEW/APPROVED/REJECTED/CANCELLED; 1 đơn đang hoạt động/sinh viên/kỳ; xét đơn/từ chối có lý do/hủy trước duyệt; quản lý chọn phòng. Duyệt tạo đặt chỗ, hợp đồng PENDING_PAYMENT từ ngày duyệt, hóa đơn đầu kỳ, ảnh chụp/kiểm toán trong một giao dịch.

**Kiểm tra:** Cùng giới; ưu tiên khu→tầng→phòng; ưu tiên sức chứa mong muốn nhưng cho phép sức chứa khác; không có phòng phù hợp→từ chối có lý do; trùng đơn đang hoạt động; giữa kỳ; tranh chấp giường cuối đồng thời; kích hoạt lỗi ảnh chụp/kiểm toán để kiểm tra hoàn tác.

**Nghiệm thu:** Không vượt sức chứa; đặt chỗ được tính vào sức chứa và số người ở; sau 7 ngày chưa thanh toán chỉ có thể xử lý, không tự hủy; tạo tất cả hoặc không tạo gì. **Tiếp theo:** Tasks 10/11.

## Wave 4 — Hợp đồng, hóa đơn và modules

### Task 10 — Hợp đồng, chuyển phòng, trả phòng/chấm dứt
**Phụ trách:** A; **Phối hợp:** B. **Phụ thuộc:** 09; giao diện điều chỉnh thống nhất với 11 trước khi hoàn tiền chuyển phòng.

**File:** Tạo `backend/app/modules/contracts/{routes,schemas,service,repository,transfer_service,checkout_service}.py`, `backend/tests/services/{test_contracts,test_transfers,test_checkout}.py`, `backend/tests/api/test_contracts_api.py`.

**Mục tiêu/kết quả:** Người quản lý duyệt/từ chối yêu cầu chuyển phòng; khi duyệt đổi room_stay/hợp đồng và ghi điều chỉnh CHARGE/REFUND theo ngày còn lại một cách nguyên tử. Trả phòng sớm chỉ được Người quản lý xác nhận/trực tiếp; công thức hoàn tiền phòng = tiền phòng đã thu × ngày còn lại ÷ (ngày kết thúc kỳ − ngày duyệt); nước/phí không hoàn; chốt điện. Người quản lý kết thúc vì hết hạn/vi phạm (lý do/ngày hiệu lực). Người quản lý xác nhận hủy sau 7 ngày chưa thanh toán.

**Kiểm tra:** Không đổi phòng trước duyệt; giới tính/sức chứa; tính theo tỷ lệ/trường hợp biên ngày; không trùng thời gian; bắt buộc quản lý; bắt buộc lý do; xác nhận ngày thứ 7; chỉ giải phóng sức chứa khi xác nhận; hoàn tác.

**Nghiệm thu:** Dòng thời gian hợp đồng nhất quán; điều chỉnh không xóa thanh toán; sức chứa phòng được giải phóng sau xác nhận. **Tiếp theo:** Task 11/12.

### Task 11 — Tạo hóa đơn, công tơ và điện
**Phụ trách:** A. **Phụ thuộc:** 08, 09, 03.

**File:** Tạo `backend/app/modules/billing/{routes,schemas,invoice_service,meter_service,repository,calculations}.py`, `backend/tests/services/{test_invoices,test_electricity}.py`, `backend/tests/api/test_billing_api.py`.

**Mục tiêu/kết quả:** Tiền phòng/sinh viên = tổng giá phòng chung mỗi kỳ ÷ sức chứa tối đa; tiền nước cố định/sinh viên/kỳ; tiền điện phòng/tháng=(chỉ số cuối−đầu)×ảnh chụp biểu giá; ảnh chụp cư dân gồm đặt chỗ và lượt ở trùng kỳ; một đại diện phòng thanh toán đủ hóa đơn phòng.

**Kiểm tra:** Công thức/làm tròn, không tiêu thụ, chỉ số cuối >= đầu, một hóa đơn/tháng, ranh giới tháng của biểu giá, ranh giới thời gian ở trùng kỳ, không có nợ cá nhân.

**Nghiệm thu:** Tính toán và làm tròn Decimal/Numeric được tài liệu hóa; công tơ/hóa đơn/cư dân được ghi nguyên tử. **Tiếp theo:** Task 12.

### Task 12 — Thanh toán thủ công toàn phần và hạn chế
**Phụ trách:** A. **Phụ thuộc:** 11, 04.

**File:** Tạo `backend/app/modules/payments/{routes,schemas,service,repository,restriction_service}.py`, `backend/tests/services/{test_payments,test_registration_restrictions}.py`, `backend/tests/api/test_payments_api.py`.

**Mục tiêu/kết quả:** Người quản lý chỉ ghi paid_at, thanh toán đủ số tiền hóa đơn, không thanh toán một phần/ghi phương thức. Trạng thái đã trả/sự kiện thanh toán nguyên tử. Điện phòng quá hạn hạn chế tất cả cư dân được ghi nhận; chỉ thanh toán chưa gỡ hạn chế; Người quản lý xác nhận gỡ.

**Kiểm tra:** Chỉ thanh toán đủ, từ chối thanh toán trùng, nhất quán trạng thái/sự kiện/kiểm toán, lỗi hoàn tác, ảnh hưởng mọi cư dân/không ảnh hưởng người ngoài, ghi rõ người gỡ/thời gian.

**Nghiệm thu:** Thanh toán chỉ ghi thêm; lịch sử hạn chế có thể kiểm toán. **Tiếp theo:** Task 15/16.

### Task 13 — Phản ánh và sự kiện chuyển trạng thái
**Phụ trách:** A; **Frontend:** B Task 22. **Phụ thuộc:** 05, 04.

**File:** Tạo `backend/app/modules/incidents/{routes,schemas,service,repository}.py`, `backend/tests/services/test_incidents.py`, `backend/tests/api/test_incidents_api.py`.

**Mục tiêu/kết quả:** SUBMITTED→RECEIVED→IN_PROGRESS→RESOLVED→CLOSED; sinh viên gửi/xem/đóng phản ánh của mình; người quản lý và quản trị viên cập nhật; incident_events chỉ ghi thêm.

**Kiểm tra:** Chuyển trạng thái hợp lệ/không hợp lệ, quyền sở hữu, sinh viên đóng, CLOSED là trạng thái cuối, người thực hiện và tính nguyên tử của sự kiện.

**Nghiệm thu:** Mọi chuyển trạng thái bất biến; không xóa mềm phản ánh; sự cố lặp lại cần phản ánh mới. **Song song:** Task 14.

### Task 14 — Thông báo
**Phụ trách:** A; **Frontend:** B Task 22. **Phụ thuộc:** 05, 03. **Song song:** Task 13.

**File:** Tạo `backend/app/modules/announcements/{routes,schemas,service,repository}.py`, `backend/tests/services/test_announcements.py`, `backend/tests/api/test_announcements_api.py`.

**Mục tiêu/kết quả:** Quản trị viên/Người quản lý soạn/đăng/lưu trữ thông báo toàn sinh viên; sinh viên đọc và ghi trạng thái đã đọc.

**Kiểm tra:** Vai trò, khả năng xem thông báo đã đăng, tính lặp lại không đổi của trạng thái đọc, ghi nhận tác giả.

**Nghiệm thu:** Chỉ trong ứng dụng, không email. **Tiếp theo:** Task 15.

### Task 15 — API lịch sử phiên bản, khôi phục và thùng rác
**Phụ trách:** A; **Phối hợp:** B. **Phụ thuộc:** 04, 06, 07, 09–12.

**File:** Tạo `backend/app/modules/history/{routes,schemas,service,repository}.py`, `backend/app/modules/trash/{routes,service}.py`, `backend/tests/api/{test_history_api,test_trash_api}.py`.

**Mục tiêu/kết quả:** Quản trị viên/Người quản lý liệt kê/đọc/khôi phục ảnh chụp của đúng năm thực thể; khôi phục thành phiên bản mới; liệt kê/khôi phục dữ liệu chủ đã xóa mềm; kiểm tra ràng buộc và phạm vi.

**Kiểm tra:** Danh sách loại cho phép; phiên bản tăng dần/lý do nguồn; không xóa thanh toán; phạm vi quản lý; từ chối sinh viên; khôi phục thất bại hoàn tác; kiểm tra duy nhất/đối tượng cha/sức chứa.

**Nghiệm thu:** Lịch sử chỉ ghi thêm; PII được kiểm soát truy cập; không làm so sánh trực quan. **Tiếp theo:** Tasks 16–17.

## Wave 5 — Bảng điều khiển và API

### Task 16 — Tổng hợp bảng tổng quan
**Phụ trách:** A; **Kiểm tra biểu đồ:** B. **Phụ thuộc:** 07–12.

**File:** Tạo `backend/app/modules/dashboard/{routes,schemas,service,queries}.py`, `backend/tests/services/test_dashboard.py`, `backend/tests/api/test_dashboard_api.py`.

**Mục tiêu/kết quả:** Chỉ số theo định nghĩa đã duyệt: sinh viên đang hoạt động/có chỗ đặt tính một lần; giường đặt trước+đang ở/sức chứa phòng hoạt động không bảo trì; phòng còn sức chứa; PAID/UNPAID/OVERDUE; tổng gộp thanh toán đủ theo khoảng paid_at.

**Kiểm tra:** Dữ liệu kiểm thử tính tay theo từng chỉ số; biên ngày; loại phòng bảo trì/đã xóa; vai trò; tổng hợp demo dưới 2s.

**Nghiệm thu:** Giá trị khớp dữ liệu kiểm thử mong đợi; không phân tích nâng cao. **Song song:** Task 17.

### Task 17 — Củng cố hợp đồng REST/lỗi/phân trang
**Phụ trách:** A; **Rà soát:** B. **Phụ thuộc:** 05–16.

**File:** Tạo/cập nhật `backend/app/api/{response,validation,pagination,request_context}.py`, `backend/tests/api/{test_error_contract,test_role_matrix}.py`; chỉ cập nhật `docs/08-api-specification.md` nếu làm rõ chi tiết triển khai.

**Mục tiêu/kết quả:** `/api/v1`, lỗi JSON, phân trang/sắp xếp/lọc, request ID, CSRF/CORS, ngữ cảnh người thực hiện, expected_version; endpoint khớp hợp đồng đã duyệt.

**Kiểm tra:** 400/401/403/404/409/422/500; ma trận vai trò; đầu vào sai định dạng; không lộ ngoại lệ SQL/bí mật; tuần tự hóa loại trường nhạy cảm.

**Nghiệm thu:** Hợp đồng được chốt với request/response mẫu; các phần frontend phụ thuộc có thể bắt đầu. **Tiếp theo:** Task 18 và các module UI.

## Wave 6 — Frontend tách riêng

### Task 18 — Khung UI/API client
**Phụ trách:** B; **Đối chiếu API:** A. **Phụ thuộc:** Task 02; đã có quy ước, công việc endpoint thực hiện sau 17.

**File:** Tạo `frontend/index.html`, `frontend/assets/css/app.css`, `frontend/assets/js/{config,api-client,auth-state,router,app}.js`, `frontend/pages/403.html`, `frontend/tests/manual-smoke-checklist.md`.

**Mục tiêu/kết quả:** Ứng dụng JS/HTML/CSS/Bootstrap độc lập; cấu hình API cơ sở, thông tin xác thực cookie/CSRF, xử lý JSON/lỗi, khung theo vai trò, khả năng đáp ứng/truy cập cơ bản.

**Kiểm tra:** Phục vụ trang tĩnh; kết nối API/xác thực/lỗi/rỗng/đang tải trên trình duyệt; điều hướng bằng bàn phím; không có URL DB/key/bí mật và không dùng công cụ Node.

**Nghiệm thu:** Mọi dữ liệu qua Flask API; không coi việc ẩn thao tác UI là biện pháp bảo mật. **Tiếp theo:** Tasks 19–23.

### Task 19 — Màn hình xác thực/hồ sơ
**Phụ trách:** B. **Phụ thuộc:** 18, API 05–06/17.

**File:** Tạo `frontend/pages/{login,register,profile}.html`, `frontend/assets/js/modules/{auth,profile}.js`, `frontend/tests/acceptance/auth-profile.md`.

**Mục tiêu/kết quả:** Đăng ký/đăng nhập/đăng xuất/hồ sơ; chỉ sửa được số điện thoại/địa chỉ.

**Kiểm tra:** Đăng ký hợp lệ/không hợp lệ/trùng, session/đăng xuất, server từ chối trường bị cấm, biểu mẫu đáp ứng màn hình, không ghi PII trong console.

**Nghiệm thu:** Không nâng quyền cục bộ; lỗi dễ tiếp cận. **Song song:** Tasks 20–23 khi API tương ứng sẵn sàng.

### Task 20 — Tự phục vụ cho Sinh viên
**Phụ trách:** B. **Phụ thuộc:** 18–19, API 09–12/17.

**File:** Tạo `frontend/pages/{student-dashboard,applications,contract,invoices}.html`, `frontend/assets/js/modules/{student-dashboard,applications,contract,invoices}.js`, `frontend/tests/acceptance/student-self-service.md`.

**Mục tiêu/kết quả:** Nộp/hủy đơn đủ điều kiện, xem phân phòng/hợp đồng/hóa đơn/thanh toán/hạn chế, yêu cầu chuyển phòng; không trả phòng sớm/thanh toán trực tuyến.

**Kiểm tra:** Luồng đầu cuối với Sinh viên tổng hợp; chỉ hủy trước duyệt; yêu cầu chuyển phòng; chỉ dữ liệu của mình; hóa đơn chỉ đọc.

**Nghiệm thu:** Thao tác UI khớp trạng thái và quyền backend; không có cổng thanh toán.

### Task 21 — UI CRUD và phân phòng cho Quản trị viên/Người quản lý
**Phụ trách:** B. **Phụ thuộc:** 18, API 06–09/15/17.

**File:** Tạo `frontend/pages/{students,facilities,periods,applications,trash}.html`, `frontend/assets/js/modules/{students,facilities,periods,application-review,trash}.js`, `frontend/tests/acceptance/manager-operations.md`.

**Mục tiêu/kết quả:** Tìm kiếm/lọc dữ liệu chủ; cấu hình kỳ; xét/duyệt/từ chối với lý do và phòng được chọn; hiển thị điều kiện; xóa mềm/khôi phục.

**Kiểm tra:** Vai trò Người quản lý/Quản trị viên; ưu tiên sức chứa và giới tính; từ chối khi hết phòng; loại phòng bảo trì/đầy/đã xóa; hộp thoại xác nhận; nhắc tải lại khi phiên bản cũ trả 409.

**Nghiệm thu:** Người quản lý có phạm vi toàn bộ khu; chỉ Quản trị viên quản lý vai trò/kiểm toán; không tự động đề xuất phòng.

### Task 22 — UI hợp đồng/hóa đơn/phản ánh/thông báo cho Người quản lý
**Phụ trách:** B. **Phụ thuộc:** 18, API 10–14/17.

**File:** Tạo `frontend/pages/{contracts,billing,incidents,announcements}.html`, `frontend/assets/js/modules/{contracts,billing,incidents,announcements}.js`, `frontend/tests/acceptance/manager-workflows.md`.

**Mục tiêu/kết quả:** Xác nhận chuyển/trả phòng/chấm dứt/hủy; ghi công tơ, hóa đơn và ngày thanh toán đủ; gỡ hạn chế; xử lý phản ánh; đăng thông báo.

**Kiểm tra:** Luồng Người quản lý trên trình duyệt; kiểm tra lý do/ngày; xác nhận sau 7 ngày; hóa đơn do server tính; chỉ thanh toán đủ; trạng thái phản ánh; sinh viên đóng; khả năng xem thông báo.

**Nghiệm thu:** UI không bao giờ ghi đè tính toán của server; xác nhận/lý do kiểm toán có ý nghĩa.

### Task 23 — UI bảng tổng quan/lịch sử
**Phụ trách:** B. **Phụ thuộc:** 18, API 15–17.

**File:** Tạo `frontend/pages/{dashboard,history}.html`, `frontend/assets/js/modules/{dashboard,history}.js`, `frontend/tests/acceptance/dashboard-history.md`.

**Mục tiêu/kết quả:** Bảng điều khiển cho Quản trị viên/Người quản lý với bộ lọc ngày/biểu đồ cơ bản; xem/khôi phục phiên bản. So sánh trực quan vẫn là chức năng nâng cao.

**Kiểm tra:** Chỉ số khớp dữ liệu kiểm thử; đang tải/rỗng/lỗi; xác nhận/lý do khôi phục và phiên bản mới; từ chối Người quản lý vào trang kiểm toán; từ chối Sinh viên vào bảng tổng quan.

**Nghiệm thu:** Không xóa thanh toán/lịch sử hoặc có chức năng so sánh trực quan.

## Wave 7 — QA, phát hành

### Task 24 — Tích hợp/hồi quy liên module
**Phụ trách:** A+B. **Phụ thuộc:** 17–23.

**File:** Tạo `backend/tests/integration/{test_end_to_end_flows,test_transaction_boundaries}.py`, `frontend/tests/acceptance/regression-checklist.md`; cập nhật `README.md`.

**Mục tiêu/kết quả:** Đăng ký→duyệt→hóa đơn→thanh toán→điện/hạn chế; chuyển/trả phòng; phản ánh; khôi phục; bảng tổng quan. Các luồng giao dịch quan trọng dùng ngữ nghĩa DB kiểm thử thực.

**Kiểm tra:** `cd backend; pytest -q`; API + frontend với DB kiểm thử; danh sách kiểm tra trình duyệt; đồng thời về sức chứa và kích hoạt lỗi.

**Nghiệm thu:** Bao phủ FR-01–FR-20; không có lỗi critical/high; đính kèm bằng chứng vào danh sách kiểm tra PR/phát hành.

### Task 25 — UAT, rà soát riêng tư/bảo mật, sửa lỗi
**Phụ trách:** B chủ trì; A sửa backend. **Phụ thuộc:** 24.

**File:** Tạo `docs/uat-checklist.md`, `docs/security-review.md`; cập nhật kiểm thử/tài liệu cho phần sửa lỗi.

**Mục tiêu/kết quả:** UAT bởi cả ba vai trò; rà soát quyền/riêng tư và xử lý dứt điểm lỗi.

**Kiểm tra:** Tài khoản tổng hợp; truy cập chéo sinh viên, nâng quyền, CSRF/CORS, PII trong log/đầu ra, phiên bản cũ, hoàn tác và khôi phục.

**Nghiệm thu:** Không có lỗi blocker/high; các vấn đề còn lại được ghi nhận và không vi phạm ràng buộc toàn vẹn/bảo mật MVP.

### Task 26 — Triển khai, diễn tập sao lưu/khôi phục và tài liệu người dùng
**Phụ trách:** A triển khai; B tài liệu người dùng/demo. **Phụ thuộc:** 25.

**File:** Tạo `docs/deployment.md`, `docs/backup-restore.md`, `docs/user-guide.md`, `docs/demo-script.md`; cập nhật `README.md`, `.env.example`.

**Mục tiêu/kết quả:** Thiết lập có thể tái lập, Supabase/HTTPS/CORS/bí mật/migration, seed/demo tổng hợp, quy trình sao lưu logic/khôi phục và hướng dẫn người dùng.

**Kiểm tra:** Thiết lập mới; migration từ DB rỗng/revision trước; sao lưu/khôi phục vào staging; kiểm tra số lượng, quan hệ, đăng nhập và bảng tổng quan. Không bao giờ ghi đè môi trường sản xuất để diễn tập.

**Nghiệm thu:** Demo chạy bằng dữ liệu tổng hợp; các bước khôi phục được ghi lại/đo lường; có bằng chứng nghiệm thu.
