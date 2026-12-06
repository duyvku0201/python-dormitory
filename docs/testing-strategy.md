# Testing Strategy — Dormitory Management MVP

## Mục đích/phạm vi

Đảm bảo mỗi module MVP có test tương ứng, mutations giữ đúng quyền, nghiệp vụ, tính nguyên tử và lịch sử. Đây là kế hoạch; chưa tạo test implementation. Chạy trên PostgreSQL test riêng với constraints tương ứng Supabase; không dùng production DB hoặc dữ liệu cá nhân thật.

## Cấp độ kiểm thử

| Level | Mục tiêu | Pass condition |
|---|---|---|
| Unit | Công thức, validator, permission và state transition | Giá trị biên đúng; lỗi nghiệp vụ bị từ chối |
| Service/integration | Nhiều model/repository trong transaction | Commit đúng; injected failure rollback toàn phần |
| API | HTTP/auth/serialization/error contract | status/body/ownership/expected_version theo spec |
| DB/migration | PostgreSQL constraints, indexes, Alembic | Upgrade rỗng thành công; DB chặn trạng thái sai |
| Frontend acceptance | Browser user flows qua API | Luồng role đúng; loading/error/empty/stale rõ ràng |
| UAT/regression | Hai thành viên test theo persona | FR-01–FR-20 đạt, không blocker/high |

## Môi trường và dữ liệu test

- DB `test` riêng (local PostgreSQL hoặc Supabase project riêng); chạy Alembic trước suite.
- Fixture factory tạo account/student/facility/period/invoice bằng dữ liệu tổng hợp; không dùng CCCD, email hay phone thật.
- Fixed clock/timezone và cleanup giúp test độc lập; concurrency dùng hai DB connections thực.
- Failure injection đặt tại service boundary; không mock transaction semantics.
- Kiểm quyền qua API kể cả UI đã ẩn action.
- Sau Task 02: `cd backend; pytest -q`; target `pytest tests/<path>::<test_name> -q`. Migration `flask db upgrade`, `flask db current`, `flask db check` nếu hỗ trợ.

## Module test matrix

| Module | Test files dự kiến | Tình huống/tiêu chí đạt |
|---|---|---|
| App/config/errors | `tests/test_health.py`, `tests/api/test_error_contract.py` | Factory/config chạy; JSON errors chuẩn; không lộ stack/SQL/secret |
| Schema/migration | `tests/db/test_schema_constraints.py` | Upgrade rỗng; FK/check/index/unique đúng; vi phạm bị DB chặn |
| Auth/RBAC | `tests/api/test_auth.py`, `tests/security/test_authorization.py`, `tests/api/test_role_matrix.py` | Signup active Student; email normalize unique; password hash; chỉ Admin promote; CSRF/CORS; actor spoof bị bỏ qua |
| Student/profile | `tests/services/test_students.py`, `tests/api/test_students_api.py` | Required fields, student_code/CCCD unique, search/page, self-edit phone/address only, ownership, PII mask, active contract blocks delete |
| Facility | `tests/services/test_facilities.py`, `tests/api/test_facilities_api.py` | Hierarchy/code unique; capacity; gender rules; derived availability; maintenance; delete/restore guards |
| Periods | `tests/services/test_periods.py`, `tests/api/test_periods_api.py` | Date/rate validation; due date; room/water fixed; điện tariff hiệu lực tháng sau |
| Applications/allocation | `tests/services/test_applications.py`, `test_room_allocation.py`, `tests/api/test_applications_api.py` | Single active app; state/reason; same gender/preference; mid-period; other capacity allowed; no-room reject; race không overbook |
| Contract/transfer/checkout | `tests/services/test_contracts.py`, `test_transfers.py`, `test_checkout.py`, `tests/api/test_contracts_api.py` | Approval date start; transfer only after approval; atomic room swap/adjustment; refund proration; manager confirmation; day-7 explicit cancel |
| Invoice/electricity | `tests/services/test_invoices.py`, `test_electricity.py`, `tests/api/test_billing_api.py` | Rent/capacity formula; water fixed; meter delta×tariff; one room-month bill; resident overlap incl. reservation |
| Payment/restriction | `tests/services/test_payments.py`, `test_registration_restrictions.py`, `tests/api/test_payments_api.py` | Full amount only; paid_at/event atomic; duplicate denied; all month occupants restricted; release requires Manager |
| Incidents | `tests/services/test_incidents.py`, `tests/api/test_incidents_api.py` | Lifecycle valid only; immutable event; student own close; closed terminal; ownership |
| Announcements | `tests/services/test_announcements.py`, `tests/api/test_announcements_api.py` | Admin/Manager publish; students read published; read state idempotent; no email |
| Version/audit/restore | `tests/services/test_versioning.py`, `test_audit.py`, `test_optimistic_locking.py`, `tests/api/test_history_api.py` | Exactly five snapshot entities; restore increments; audit append-only; stale 409 no mutation; roles; paid invoice restore cannot erase payment |
| Trash | `tests/services/test_soft_delete_restore.py`, `tests/api/test_trash_api.py` | Eligible masters only; child/key/parent/capacity guards; failed restore preserves prior state/history |
| Dashboard | `tests/services/test_dashboard.py`, `tests/api/test_dashboard_api.py` | Counts/fill/available/payment states/gross collected by paid_at exactly match fixture; student denied; demo target <2s |
| Frontend | `frontend/tests/acceptance/*.md` | Role flows, errors/loading/empty, CSRF/session, filters, stale 409, keyboard/mobile; backend remains authority |
| E2E/release | `tests/integration/test_end_to_end_flows.py`, `test_transaction_boundaries.py`, `frontend/tests/acceptance/regression-checklist.md` | Signup→approve→pay→electric debt/release; transfer/checkout; incident; restore; dashboard; rollback |

## Critical invariants / fault tests

1. **Atomic approval:** ép lỗi contract/invoice/snapshot/audit; không có application approved, reservation, invoice, version hoặc audit dang dở.
2. **Không overbook:** hai session tranh chỗ cuối; chỉ một cấp thành công, session kia nhận conflict/reselect/reject path.
3. **Atomic payment:** payment event lỗi thì invoice vẫn UNPAID; retry hợp lệ một lần.
4. **Optimistic lock:** hai lần sửa version N; lần sau commit N+1, lần còn lại expected N trả 409 và không ghi history.
5. **Restore safety:** parent/code/capacity/payment conflict không xóa payment hoặc sửa snapshot cũ.
6. **Ngày/tiền:** ngày duyệt, biên kỳ/tháng, tariff mới, zero remaining days, early checkout denominator, due date vs overdue, overlap tháng.
7. **Authorization/privacy:** mọi role/resource matrix; CCCD masked ở list; secret/PII không cần thiết vắng khỏi log/audit.

## Release gates

- Task chỉ merge khi test mục tiêu và module suite pass.
- Migration thử trên DB sạch và được hai người review; không dùng production để test.
- Mỗi FR-01–FR-20 map tới automated test hoặc manual acceptance case.
- Concurrency, rollback, permissions, payment, allocation, restore và billing boundary là bắt buộc.
- Trước UAT: backend suite, frontend acceptance, migration checks pass. Trước demo: không blocker/high; medium/low còn lại được ghi lại.
- Test report ghi commit, command, result, skipped tests; dữ liệu tổng hợp.
