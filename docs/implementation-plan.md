# Kế hoạch triển khai — MVP quản lý ký túc xá

> **Dành cho tác nhân thực hiện:** KỸ NĂNG PHỤ BẮT BUỘC: Dùng `superpowers:subagent-driven-development` (khuyến nghị) hoặc `superpowers:executing-plans` để thực hiện kế hoạch theo từng công việc. Các bước dùng cú pháp ô chọn (`- [ ]`) để theo dõi.

> **Trạng thái:** Kế hoạch triển khai đã được người dùng duyệt. Wave 0 (Tasks 01–02) hoàn tất; dừng tại đây và chờ xác nhận trước Wave 1.

**Mục tiêu:** Xây dựng MVP quản lý ký túc xá theo thiết kế đã duyệt, có nghiệp vụ nội trú, hóa đơn, lịch sử dữ liệu và giao diện riêng, kèm kiểm thử/tiêu chí nghiệm thu cho từng mô-đun.

**Kiến trúc:** Flask cung cấp REST API; ứng dụng JavaScript/HTML/CSS/Bootstrap gọi API. Backend dùng SQLAlchemy và Alembic với PostgreSQL Supabase; tầng dịch vụ giữ quy tắc nghiệp vụ, quyền truy cập và giao dịch. Không thay kiến trúc, thêm Node.js/Prisma, hoặc kết nối cơ sở dữ liệu từ trình duyệt.

**Công nghệ:** Python, Flask, SQLAlchemy, Alembic, PostgreSQL (Supabase), JavaScript/HTML/CSS/Bootstrap, pytest; Pandas/NumPy/Matplotlib cho phần tổng hợp/biểu đồ MVP khi hữu ích.

**Đặc tả:** [docs/superpowers/specs/2026-12-06-dormitory-management-design.md](superpowers/specs/2026-12-06-dormitory-management-design.md), ERD [05](05-database-erd.md), phiên bản [06](06-data-versioning.md), xóa mềm/kiểm toán [07](07-soft-delete-audit-log.md), API [08](08-api-specification.md).

## Ràng buộc toàn cục

- Giữ Flask REST API và frontend JavaScript/HTML/CSS/Bootstrap tách riêng; trình duyệt chỉ gọi API.
- PostgreSQL Supabase là cơ sở dữ liệu; SQLAlchemy là ORM Python; Alembic quản lý mọi thay đổi lược đồ.
- Vai trò MVP: Quản trị viên, Người quản lý, Sinh viên; backend là nơi kiểm tra quyền cuối cùng.
- Ảnh chụp JSONB chỉ dành cho hồ sơ sinh viên, phòng, đơn đăng ký, hợp đồng và hóa đơn. Thanh toán, chuyển trạng thái sự cố và các thực thể có thể thay đổi còn lại dùng sự kiện hoặc nhật ký kiểm toán chỉ ghi thêm.
- Mỗi thay đổi nghiệp vụ cập nhật bản ghi hiện tại, ảnh chụp (nếu áp dụng) và kiểm toán/sự kiện trong một giao dịch; khôi phục tạo phiên bản mới; `expected_version` cũ trả về mã 409.
- Xóa mềm/khôi phục chỉ áp dụng cho thực thể dữ liệu chủ theo đặc tả; không xóa vĩnh viễn giao dịch. Không sửa/xóa sự kiện thanh toán hoặc kiểm toán.
- Tiền phòng/nước/phí thu đầu kỳ; điện tính theo phòng/tháng; thanh toán MVP ghi nhận toàn phần thủ công.
- Không bắt đầu tính năng nâng cao trước khi tiêu chí MVP được chấp nhận.
- Dữ liệu kiểm thử/demo phải tổng hợp, không dùng CCCD thật, thông tin bí mật hoặc bản xuất dữ liệu sản xuất.

## Các điểm cần rà soát trong kiểm thử

1. Tranh chấp sức chứa phòng khi hai duyệt đồng thời — Task 09 kiểm tra khóa/đặt chỗ nguyên tử, không thể vượt sức chứa.
2. Giao dịch lỗi giữa các bước ghi ảnh chụp/kiểm toán/thanh toán — Tasks 04, 09, 12 kiểm tra hoàn tác toàn bộ.
3. Quyền truy cập chéo sinh viên/vai trò và trường thông tin cá nhân — Tasks 05, 06, 16; kiểm tra API trực tiếp, không chỉ ẩn nút giao diện.
4. Ranh giới ngày/kỳ/tháng khi đăng ký giữa kỳ, chuyển/trả phòng, công tơ và tính theo tỷ lệ — Tasks 08, 10 kiểm thử ngày biên bằng dữ liệu kiểm thử.
5. Khôi phục dữ liệu xung đột hoặc hóa đơn đã thanh toán — Tasks 04, 12, 15 kiểm thử không xóa thanh toán/lịch sử và từ chối vi phạm ràng buộc.

## Thứ tự phụ thuộc

| Wave | Tasks | Phụ thuộc / điều kiện đầu ra | Song song |
|---|---|---|---|
| 0. Nền dự án | 01–02 | Kho mã, quy ước, khung ứng dụng/kiểm thử và quy ước API/lỗi | Không; 01 trước 02 |
| 1. Schema | 03 | ERD đã duyệt; thực thể/ràng buộc và migration đầu tiên | Thành viên B có thể chuẩn bị khung UI Task 18 sau khi có quy ước |
| 2. Nền dữ liệu | 04–06 | Đã áp dụng migration Task 03 | 04 rồi (05 ∥ 06) |
| 3. Nghiệp vụ nội trú | 07–10 | Xác thực, cơ sở vật chất, kỳ lưu trú, dịch vụ giao dịch/phiên bản | 07 ∥ 08; 09 cần cả hai; 10 cần 09 và điều chỉnh tài chính |
| 4. Tài chính và tương tác | 11–15 | 09–10, giao dịch/lịch sử dùng chung | 11 → 12; 13 ∥ 14; 15 sau các thực thể tương ứng |
| 5. API tổng hợp | 16–17 | Các endpoint nghiệp vụ | 16 ∥ 17 sau các module phía trên |
| 6. Frontend | 18–23 | Hợp đồng API ổn định; endpoint theo màn hình | 18 sớm sau 02; các trang 19–23 song song theo module sau 18/API tương ứng |
| 7. QA/phát hành | 24–26 | Backend và frontend tích hợp | Tuần tự: hồi quy → UAT/bảo mật → triển khai/tài liệu/diễn tập khôi phục |

**Quy tắc song song:** Thành viên A (backend/cơ sở dữ liệu) phụ trách lược đồ, dịch vụ và API; thành viên B (frontend/QA) phụ trách frontend, kịch bản nghiệm thu và rà soát API. Không đồng thời chỉnh cùng migration hoặc hợp đồng dùng chung. Backend công bố hợp đồng yêu cầu/phản hồi/lỗi trước khi mô-đun giao diện phụ thuộc bắt đầu. Mọi thay đổi hợp nhất đều qua rà soát của thành viên kia.

## Phân công hai thành viên

- **Thành viên A — Backend/Database:** Tasks 01–17, Task 24 phần service/DB, Task 26 triển khai backend/migration/sao lưu.
- **Thành viên B — Frontend/QA:** Tasks 18–23, Task 24 phần tích hợp frontend/API, Task 25 UAT/hồi quy, Task 26 hướng dẫn người dùng/demo.
- **Cả hai:** quy ước, chốt hợp đồng API trước UI, rà soát migration/PR, cùng rà soát duyệt/chuyển phòng/thanh toán/khôi phục, nghiệm thu cuối.

Công việc và file cụ thể ở [task-breakdown.md](task-breakdown.md); ma trận kiểm thử module ở [testing-strategy.md](testing-strategy.md); nhánh/PR ở [git-workflow.md](git-workflow.md).

## Cổng nghiệm thu MVP

- Mọi migration chạy từ DB rỗng và nâng cấp DB hiện có; ràng buộc/chỉ mục và ghi chú hoàn tác được rà soát.
- Bộ kiểm thử đơn vị/dịch vụ/API/cơ sở dữ liệu/nghiệm thu giao diện cho từng mô-đun đều đạt; kiểm thử hoàn tác, xung đột lạc quan, tranh chấp sức chứa, phân quyền, trường hợp biên hóa đơn/ngày và khôi phục.
- Các yêu cầu chức năng FR-01–FR-20 đều có kiểm thử/tiêu chí tương ứng.
- Không có lỗi blocker/high về quyền truy cập, vượt sức chứa, mất lịch sử/thanh toán hoặc sai số tiền.
- Thực hiện hướng dẫn cài đặt, migration, tạo dữ liệu mẫu tổng hợp, demo và khôi phục bản sao lưu.
- Chỉ sau khi đạt các điều kiện trên mới xem xét phạm vi nâng cao.

## Thứ tự task chi tiết

01 → 02 → 03 → 04 → (05 ∥ 06) → (07 ∥ 08) → 09 → 10 → 11 → 12; (13 ∥ 14) → 15 → (16 ∥ 17) → 18 → (19 ∥ 20 ∥ 21 ∥ 22 ∥ 23) → 24 → 25 → 26. Điều kiện chi tiết của từng task nằm trong [task-breakdown.md](task-breakdown.md).