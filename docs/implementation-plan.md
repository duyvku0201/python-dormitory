# Implementation Plan — Dormitory Management MVP

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Trạng thái:** Implementation Plan đã được người dùng duyệt. Wave 0 (Tasks 01–02) hoàn tất; dừng tại đây và chờ xác nhận trước Wave 1.

**Mục tiêu:** Xây dựng MVP quản lý ký túc xá theo thiết kế đã duyệt, có nghiệp vụ nội trú, hóa đơn, lịch sử dữ liệu và giao diện riêng, kèm kiểm thử/tiêu chí nghiệm thu cho từng module.

**Kiến trúc:** Flask cung cấp REST API; ứng dụng JavaScript/HTML/CSS/Bootstrap gọi API. Backend dùng SQLAlchemy và Alembic với PostgreSQL Supabase; service layer giữ quy tắc nghiệp vụ, quyền truy cập và transaction. Không thay kiến trúc, thêm Node.js/Prisma, hoặc kết nối DB từ trình duyệt.

**Tech stack:** Python, Flask, SQLAlchemy, Alembic, PostgreSQL (Supabase), JavaScript/HTML/CSS/Bootstrap, pytest; Pandas/NumPy/Matplotlib cho phần tổng hợp/biểu đồ MVP khi hữu ích.

**Spec:** [docs/superpowers/specs/2026-12-06-dormitory-management-design.md](superpowers/specs/2026-12-06-dormitory-management-design.md), ERD [05](05-database-erd.md), versioning [06](06-data-versioning.md), soft-delete/audit [07](07-soft-delete-audit-log.md), API [08](08-api-specification.md).

## Global Constraints — Ràng buộc toàn cục

- Giữ Flask REST API và frontend JavaScript/HTML/CSS/Bootstrap tách riêng; browser chỉ gọi API.
- PostgreSQL Supabase là DB; SQLAlchemy là ORM Python; Alembic quản lý mọi schema change.
- Vai trò MVP: Administrator, Dormitory Manager, Student; backend là nơi kiểm tra quyền cuối cùng.
- Snapshot JSONB chỉ cho Student profile, Room, Application, Contract, Invoice. Payment, incident transitions và mutable entities còn lại dùng event/audit append-only.
- Mỗi mutation nghiệp vụ cập nhật current row, snapshot (nếu áp dụng) và audit/event trong một transaction; restore tạo version mới; stale `expected_version` trả 409.
- Soft delete/restore chỉ áp dụng master entity theo spec; không hard-delete giao dịch. Không sửa/xóa payment/audit event.
- Tiền phòng/nước/phí thu đầu kỳ; điện tính theo phòng/tháng; thanh toán MVP ghi nhận toàn phần thủ công.
- Không bắt đầu tính năng nâng cao trước khi tiêu chí MVP được chấp nhận.
- Dữ liệu test/demo phải tổng hợp, không dùng CCCD thật, secrets hoặc production dump.

## Review Focus — Các điểm cần rà soát trong kiểm thử

1. Tranh chấp sức chứa phòng khi hai duyệt đồng thời — Task 09 kiểm tra khóa/atomic reservation, không thể vượt capacity.
2. Transaction lỗi giữa snapshot/audit/payment — Tasks 04, 09, 12 kiểm tra rollback toàn phần.
3. Quyền truy cập chéo sinh viên/role và trường PII — Tasks 05, 06, 16; kiểm tra API trực tiếp, không chỉ ẩn nút UI.
4. Ranh giới ngày/kỳ/tháng khi đăng ký giữa kỳ, chuyển/trả phòng, công tơ và prorate — Tasks 08, 10 kiểm thử ngày biên bằng fixtures.
5. Khôi phục dữ liệu xung đột hoặc hóa đơn đã thanh toán — Tasks 04, 12, 15 kiểm thử không xóa payment/lịch sử và từ chối vi phạm ràng buộc.

## Thứ tự dependency

| Wave | Tasks | Dependency / điều kiện đầu ra | Song song |
|---|---|---|---|
| 0. Nền dự án | 01–02 | Repo, conventions, app/test skeleton và API/error conventions | Không; 01 trước 02 |
| 1. Schema | 03 | ERD đã duyệt; entity/constraints và migration đầu tiên | Member B có thể chuẩn bị UI shell Task 18 sau conventions |
| 2. Nền dữ liệu | 04–06 | Task 03 migrated | 04 rồi (05 ∥ 06) |
| 3. Nghiệp vụ nội trú | 07–10 | Auth, facilities, stay period, transaction/version service | 07 ∥ 08; 09 cần cả hai; 10 cần 09 và điều chỉnh tài chính |
| 4. Tài chính và tương tác | 11–15 | 09–10, shared transaction/history | 11 → 12; 13 ∥ 14; 15 sau các entity tương ứng |
| 5. API tổng hợp | 16–17 | Các endpoint nghiệp vụ | 16 ∥ 17 sau modules phía trên |
| 6. Frontend | 18–23 | API contract ổn định; endpoint theo màn hình | 18 sớm sau 02; các trang 19–23 song song theo module sau 18/API tương ứng |
| 7. QA/release | 24–26 | Backend và frontend tích hợp | Tuần tự: regression → UAT/security → deploy/docs/restore rehearsal |

**Quy tắc song song:** Member A (backend/database) sở hữu schema, services và API; Member B (frontend/QA) sở hữu frontend, acceptance scenarios và API review. Không đồng thời chỉnh cùng migration hoặc shared contract. Backend công bố request/response/error contract trước khi UI module phụ thuộc bắt đầu. Mọi merge qua review của thành viên kia.

## Phân công hai thành viên

- **Thành viên A — Backend/Database:** Tasks 01–17, Task 24 phần service/DB, Task 26 backend deploy/migration/backup.
- **Thành viên B — Frontend/QA:** Tasks 18–23, Task 24 phần frontend/API integration, Task 25 UAT/regression, Task 26 user guide/demo.
- **Cả hai:** conventions, API contract freeze trước UI, review migration/PR, pair review approval/transfer/payment/restore, nghiệm thu cuối.

Task và file cụ thể ở [task-breakdown.md](task-breakdown.md); module test matrix ở [testing-strategy.md](testing-strategy.md); nhánh/PR ở [git-workflow.md](git-workflow.md).

## Cổng nghiệm thu MVP

- Mọi migration chạy từ DB rỗng và nâng cấp DB hiện có; constraints/indexes và rollback notes được review.
- Unit/service/API/DB/UI acceptance suite cho từng module chạy xanh; test rollback, optimistic conflict, capacity race, authorization, billing/date boundary và restore.
- Functional Requirements FR-01–FR-20 đều có test/tiêu chí tương ứng.
- Không có blocker/high về quyền truy cập, overbooking, mất lịch sử/thanh toán hoặc sai số tiền.
- Hướng dẫn cài đặt, migrate, seed synthetic data, demo và khôi phục backup được thực hiện.
- Chỉ sau khi cổng trên đạt mới xem xét advanced scope.

## Thứ tự task chi tiết

01 → 02 → 03 → 04 → (05 ∥ 06) → (07 ∥ 08) → 09 → 10 → 11 → 12; (13 ∥ 14) → 15 → (16 ∥ 17) → 18 → (19 ∥ 20 ∥ 21 ∥ 22 ∥ 23) → 24 → 25 → 26. Điều kiện chi tiết của từng task nằm trong [task-breakdown.md](task-breakdown.md).

## Trạng thái triển khai

- [x] Task 01 — Repo conventions and collaboration workflow
- [x] Task 02 — Flask application and testing skeleton
- [x] Task 03 — Database schema and baseline migration (implementation and offline Alembic SQL verified; online PostgreSQL upgrade and second review pending)
