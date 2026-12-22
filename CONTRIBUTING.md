# Hướng dẫn đóng góp

Kho mã này tuân theo kiến trúc MVP và ranh giới các module đã được phê duyệt. Đọc hướng dẫn này cùng [kế hoạch triển khai](docs/implementation-plan.md), [phân rã công việc](docs/task-breakdown.md), [kiến trúc hệ thống](docs/04-system-architecture.md), [đặc tả REST API](docs/08-api-specification.md), [chiến lược kiểm thử](docs/testing-strategy.md) và [quy trình Git](docs/git-workflow.md).

## Các quyết định kỹ thuật đã được phê duyệt

- Backend: Python và Flask REST API. Truy cập dữ liệu qua SQLAlchemy; Alembic là cách duy nhất để thay đổi schema cơ sở dữ liệu. PostgreSQL được lưu trữ trên Supabase.
- Frontend: ứng dụng JavaScript thuần, HTML, CSS và Bootstrap riêng biệt. Ứng dụng giao tiếp với backend qua JSON HTTP API; không bao giờ kết nối trực tiếp với cơ sở dữ liệu.
- Kiểm thử: pytest. Dùng cơ sở dữ liệu kiểm thử riêng với các ràng buộc PostgreSQL tương ứng môi trường đích và chỉ dùng dữ liệu kiểm thử tổng hợp.
- Không thêm Node.js, Prisma, ORM khác hoặc framework mới. Không thêm công cụ lint hay định dạng chỉ để áp đặt kiểu mã. Thảo luận trước khi thực hiện thay đổi kiến trúc thực sự cần thiết.

## Tổ chức mã nguồn

Giữ phần triển khai trong cấu trúc đích tại `docs/task-breakdown.md` và ranh giới tại `docs/04-system-architecture.md`:

- `backend/app/api/` chứa các thành phần API dùng chung như xử lý lỗi; `backend/app/security/` chứa các hàm hỗ trợ xác thực và phân quyền; `backend/app/models/` chứa các thực thể SQLAlchemy.
- `backend/app/modules/<module>/` chứa `routes.py`, `schemas.py`, `service.py` và `repository.py` của module (cùng các file nhỏ liên quan chặt chẽ khi kế hoạch công việc quy định). Route kiểm tra/tuần tự hóa dữ liệu; service chịu trách nhiệm về quy tắc nghiệp vụ, quyền, giao dịch, phiên bản và kiểm toán; repository chịu trách nhiệm truy vấn lưu trữ.
- Ranh giới service giữa các module phải rõ ràng. Route không được bỏ qua service để thay đổi thực thể nghiệp vụ.
- `backend/migrations/` chứa môi trường và các revision Alembic. Không bao giờ sửa revision đã chia sẻ hoặc đã áp dụng; hãy thêm revision sửa lỗi.
- `backend/tests/` được tổ chức theo các mối quan tâm/module, ví dụ `tests/api/`, `tests/db/`, `tests/security/` và `tests/services/`. Frontend tách biệt; danh sách kiểm tra nghiệm thu đặt trong `frontend/tests/acceptance/` theo kế hoạch.
- Đặt tài liệu trong `docs/`; không thêm module nghiệp vụ, model, schema hoặc phụ thuộc trong công việc chỉ thay đổi tài liệu.

## Quy ước Python và API

- Dùng bốn dấu cách để thụt lề, UTF-8 và các dòng dễ đọc. Tuân theo `snake_case` chuẩn Python cho module, package, hàm, phương thức và biến; `PascalCase` cho lớp; `UPPER_SNAKE_CASE` cho hằng số module. Ưu tiên tên rõ ràng và hàm nhỏ có một trách nhiệm cụ thể.
- Dùng chú thích kiểu cho các hàm hỗ trợ service/API công khai khi giúp làm rõ đầu vào và đầu ra. Giữ phần xử lý request Flask ngắn gọn: kiểm tra đầu vào, gọi service và tuần tự hóa kết quả.
- Dùng `snake_case` cho bảng và cột cơ sở dữ liệu. Lớp thực thể/model dùng tên `PascalCase` số ít; khóa ngoại kết thúc bằng `_id`; dấu thời gian dùng tên `_at` rõ ràng và giá trị có múi giờ. Dùng định danh UUID và các ràng buộc/chỉ mục cơ sở dữ liệu theo thiết kế đã phê duyệt. Không tự đặt tên khác hoặc nhân đôi trạng thái ngoài thực thể/module sở hữu.
- Route API dùng `/api/v1`, tên tài nguyên số nhiều, phần thân JSON và hợp đồng endpoint trong `docs/08-api-specification.md`. Danh sách có sắp xếp ổn định, lọc và phân trang. Thay đổi có phiên bản yêu cầu `expected_version`; thay đổi quản trị cần lý do phải nhận lý do đó.
- Phản hồi thành công dùng cấu trúc JSON tài nguyên/tập hợp được mô tả cho endpoint. Lỗi luôn dùng `{ "error": { "code": "...", "message": "...", "details": {} } }`. Ánh xạ lỗi kiểm tra dữ liệu sang 400, chưa xác thực sang 401, phạm vi bị cấm sang 403, tài nguyên không tồn tại/bị ẩn sang 404, xung đột phiên bản cũ/duy nhất/sức chứa sang 409, chuyển trạng thái không hợp lệ sang 422 và lỗi bất ngờ sang 500 chung kèm request ID.
- Không bao giờ trả stack trace, SQL, thông tin xác thực, token hoặc CCCD đầy đủ trong lỗi API hay log. Ghi ngữ cảnh request/lỗi hữu ích và che hoặc bỏ trường nhạy cảm. Người thực hiện và vai trò lấy từ phiên đã xác thực, không bao giờ từ trường do bên gọi cung cấp.
- Giữ các thay đổi, bản chụp, kiểm toán/sự kiện và bản ghi liên quan trong cùng một giao dịch. Lịch sử thanh toán và kiểm toán/sự kiện chỉ được ghi thêm. Xóa mềm/khôi phục chỉ áp dụng cho thực thể dữ liệu chủ đủ điều kiện và phải tuân theo các ràng buộc thiết kế.

## Lỗi và kiểm tra dữ liệu

Kiểm tra kiểu, trường bắt buộc, định dạng, khoảng giá trị, quyền sở hữu, phân quyền và điều kiện tiên quyết của vòng đời tại ranh giới API/service. Dùng mã lỗi ổn định và thông báo an toàn, có thể hành động; đặt thông tin kiểm tra từng trường trong `details` mà không lặp lại bí mật hay giá trị nhạy cảm. Ánh xạ xung đột nghiệp vụ đã biết sang trạng thái HTTP được tài liệu hóa. Không bắt rồi bỏ qua ngoại lệ bất ngờ: để bộ xử lý lỗi chung ghi traceback đã loại bỏ dữ liệu nhạy cảm và trả về cấu trúc lỗi 500 chung.

## Kiểm thử

- Thêm/cập nhật kiểm thử pytest cho thay đổi hành vi. Đặt tên file `test_<subject>.py` và kiểm thử `test_<behavior>_<expected_result>`; tổ chức theo API, DB, bảo mật, service hoặc module như trong phân rã công việc.
- Ưu tiên kiểm tra hành vi ở mức hẹp nhất có ích, sau đó chạy kiểm thử mục tiêu và bộ kiểm thử module liên quan. Sau Task 02, bộ kiểm thử backend đầy đủ là `cd backend; pytest -q`; kiểm thử mục tiêu dùng `pytest tests/<path> -q` từ `backend/`.
- Dữ liệu kiểm thử phải xác định, độc lập và tổng hợp. Không dùng CCCD, tên/thông tin liên hệ, thông tin xác thực, bản dump hoặc cơ sở dữ liệu sản xuất thực tế. Bảo đảm đồng thời và giao dịch cần kết nối PostgreSQL kiểm thử khi chiến lược yêu cầu; mock không thay thế được các kiểm tra đó.
- Theo `docs/testing-strategy.md` để xem ma trận module và các trường hợp quan trọng về hoàn tác, phân quyền, đồng thời, tiền/ngày và khôi phục. Không thêm công cụ chỉ để định dạng/lint.

## Cấu hình và dữ liệu nhạy cảm

Sao chép `.env.example` ở thư mục gốc thành `.env` cục bộ và điền các giá trị chỉ dùng tại máy. File mẫu chứa giá trị giữ chỗ, không phải thông tin xác thực có thể sử dụng. Giữ mọi bí mật và URL cơ sở dữ liệu ở backend; không bao giờ đặt service key hoặc URL DB trong file frontend. `.env`, thông tin xác thực, bản xuất cơ sở dữ liệu và các thư mục `data/`/`exports/` bị bỏ qua. Lưu bản dump SQL trong `database-dumps/` hoặc `dumps/`, hoặc đặt tên bản xuất SQL ở thư mục gốc theo mẫu `*-export.sql` (ví dụ `prod-export.sql`); các file nguồn `.sql` thông thường vẫn được theo dõi. Dùng dữ liệu kiểm thử tổng hợp cho demo và kiểm thử. Nếu bí mật hoặc dữ liệu cá nhân vô tình được commit, coi như đã lộ: xoay vòng/thu hồi bí mật và thông báo cho người bảo trì; chỉ xóa ở commit sau là không đủ.

## Nhánh, commit, pull request và rà soát

Theo `docs/git-workflow.md`. Tạo nhánh ngắn hạn từ `main` hiện tại: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>` hoặc `test/<module>`. Tạo commit tập trung, dùng câu mệnh lệnh với tiền tố `feat:`, `fix:`, `test:` hoặc `docs:`. Mở một PR cho mỗi công việc gắn kết; nêu ID công việc, mục đích/phạm vi, phụ thuộc, kiểm tra/bằng chứng và ảnh hưởng đến migration/cấu hình nếu có. Yêu cầu một đồng đội rà soát; cả hai người rà soát mọi migration và thay đổi liên quan đến duyệt, chuyển phòng, thanh toán hoặc khôi phục. Xử lý phản hồi và chạy lại các kiểm tra bị ảnh hưởng trước khi merge. Phương thức merge của kho mã là **squash merge**; PR phải được merge bằng squash với tiêu đề commit cuối có tính mô tả.

Với migration, nêu ghi chú nâng cấp/hoàn tác và ảnh hưởng đến schema/ràng buộc/chỉ mục, kiểm thử từ DB kiểm thử sạch và nhận lượt rà soát thứ hai. Không viết lại migration đã chia sẻ/áp dụng. Xem tài liệu quy trình để biết danh sách kiểm tra và điều kiện phát hành.
