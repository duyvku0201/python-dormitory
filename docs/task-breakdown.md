# Task Breakdown — MVP

> Đây là target layout implementation theo module boundaries đã duyệt. Giữ Flask/Python + frontend JavaScript độc lập. Có thể bổ sung file nhỏ trong cùng module, nhưng không thay ranh giới kiến trúc nếu chưa được duyệt.

## Quy ước

- A: backend/database. B: frontend/QA. Cả hai review shared contracts và migrations.
- Behavior change theo TDD: viết test thất bại, chạy target, implement tối thiểu, chạy target và module suite, rồi mới merge.
- Backend test target: `pytest <target> -q`; suite: `cd backend; pytest -q`. Frontend dùng browser acceptance/manual checklist phù hợp; không thêm Node toolchain.
- Mỗi migration review bởi A+B, có upgrade/rollback note. Không sửa migration đã chia sẻ/applied.

## Wave 0 — Nền dự án

### Trạng thái

- [x] Task 01 — Repo và quy ước cộng tác (hoàn tất, đã review)
- [x] Task 02 — Flask skeleton, config và test harness (hoàn tất, tests và review đạt)
- [x] Task 03 — SQLAlchemy schema và baseline migration (implementation hoàn tất; chờ chạy upgrade trên PostgreSQL test riêng và review migration của B)

### Task 01 — Repo và quy ước cộng tác
**Owner:** A; **Review:** B. **Depends on:** —

**Files:** Create `.gitignore`, `.env.example`, `CONTRIBUTING.md`; update `README.md`, `docs/git-workflow.md`.

**Mục tiêu/kết quả:** Repo sạch, nhánh/PR/review/secrets/demo-data được quy định; môi trường local cấu hình an toàn.

**Kiểm tra:** `git status --short`; xác nhận `.env`/dump/PII bị ignore; B làm theo hướng dẫn mở PR mẫu.

**Nghiệm thu:** Không có secret; workflow review và migration rõ; README trỏ đúng hướng dẫn. **Tiếp theo:** Task 02.

### Task 02 — Flask skeleton, config và test harness
**Owner:** A; **Pair:** A+B. **Depends on:** 01.

**Files:** Create `backend/pyproject.toml`, `backend/wsgi.py`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/extensions.py`, `backend/app/api/__init__.py`, `backend/app/api/errors.py`, `backend/tests/conftest.py`, `backend/tests/test_health.py`, `backend/.env.example`; update `README.md`.

**Mục tiêu/kết quả:** App factory, config theo environment, extensions SQLAlchemy/Alembic/test client, JSON error envelope, health route; DB test cô lập.

**Kiểm tra:** `cd backend; pytest tests/test_health.py -q`; app chạy với test/dev; health 200; errors có schema JSON; config lỗi không in secrets.

**Nghiệm thu:** App import/run được, test config cô lập, không DB access từ frontend, không Node/Prisma. **Tiếp theo:** Task 03.

## Wave 1 — Schema/migration

### Task 03 — SQLAlchemy schema và baseline migration
**Owner:** A; **Migration review:** B. **Depends on:** 02.

**Files:** Create `backend/app/models/{__init__,base,account,student,facility,period,application,contract,invoice,payment,incident,announcement,history}.py`; `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_initial_schema.py`; `backend/tests/db/test_schema_constraints.py`.

**Mục tiêu/kết quả:** Schema theo ERD: accounts/students, zones/floors/rooms, periods/tariffs, applications/contracts/room_stays, invoices/payments/adjustments/residents/restrictions, incidents/events, announcements/reads, versions/audit. UUID, FK RESTRICT, check/unique/partial indexes, timezone timestamps, Numeric(12,2), JSONB, soft-delete/version fields đúng entity.

**Kiểm tra:** `flask db upgrade` trên DB test rỗng; `flask db current`; `flask db check` nếu hỗ trợ; pytest capacity 4/6/8, duplicate keys/active app/electric bill, meter, invoice owner XOR, paid_at và unique version.

**Nghiệm thu:** Upgrade tạo schema; downgrade chỉ được thử ở disposable DB; cả hai review migration; không còn schema drift. **Tiếp theo:** Task 04.

## Wave 2 — Toàn vẹn dữ liệu

### Task 04 — Transaction, locking, versioning, audit, soft delete/restore core
**Owner:** A; **Pair review:** B. **Depends on:** 03.

**Files:** Create `backend/app/services/{unit_of_work,versioning,audit,soft_delete,restore}.py`, `backend/app/models/mixins.py`, `backend/tests/services/{test_versioning,test_audit,test_soft_delete_restore,test_transactions,test_optimistic_locking}.py`.

**Mục tiêu/kết quả:** Transaction service thống nhất; snapshots JSONB đúng 5 entity; append-only audit/events; restore tạo version mới; restore/delete validate unique key, parent, children/occupancy và paid status; stale expected_version conflict.

**Kiểm tra:** pytest service tests; fault injection snapshot/audit insert chứng minh rollback; hai session cùng expected version chứng minh một commit và conflict; restore invoice không xóa payment.

**Nghiệm thu:** Current+snapshot+audit atomic; snapshot không có secret/hash; audit/version không có update/delete path. **Tiếp theo:** Tasks 05 và 06.

### Task 05 — Authentication, session, role/ownership policy
**Owner:** A; **Review:** B. **Depends on:** 04.

**Files:** Create `backend/app/modules/auth/{routes,schemas,service,repository}.py`, `backend/app/security/{passwords,sessions,permissions}.py`, `backend/tests/api/test_auth.py`, `backend/tests/security/test_authorization.py`.

**Mục tiêu/kết quả:** Signup/login/logout/me; password hash; secure cookie/CSRF/CORS config; role Student mặc định; chỉ Admin nâng Manager; actor từ session; RBAC và ownership helpers.

**Kiểm tra:** Signup/login/logout, normalized email uniqueness, role defaults/promotion, invalid credentials, session/CSRF/CORS, matrix ba role; client-supplied role/actor_id không có tác dụng.

**Nghiệm thu:** 401 unauthenticated, 403/404 permission semantics theo API contract; Student không đọc dữ liệu người khác; không password reset. **Tiếp theo:** Task 06 và 07/08.

### Task 06 — Student profile, CRUD và search
**Owner:** A; **Frontend prep:** B có thể bắt đầu Task 18. **Depends on:** 05.

**Files:** Create `backend/app/modules/students/{routes,schemas,service,repository}.py`, `backend/tests/services/test_students.py`, `backend/tests/api/test_students_api.py`.

**Mục tiêu/kết quả:** Profile signup, Manager/Admin CRUD/search/filter, soft delete/restore guarded; Student chỉ sửa phone/address; JSON snapshot/audit; PII list masking.

**Kiểm tra:** Required fields, duplicate student_code/CCCD, pagination/search, forbidden field edits/other profile, admin/manager CRUD, active contract delete blocked, restore conflict, version/audit.

**Nghiệm thu:** FR-01–03 đạt; CCCD không lộ toàn phần trong list/log. **Song song:** Task 07 và 08.

## Wave 3 — Facility và lưu trú

### Task 07 — Khu/tầng/phòng
**Owner:** A; **UI contract review:** B. **Depends on:** 04, 05.

**Files:** Create `backend/app/modules/facilities/{routes,schemas,service,repository}.py`, `backend/tests/services/test_facilities.py`, `backend/tests/api/test_facilities_api.py`.

**Mục tiêu/kết quả:** CRUD/search/filter; gender designation; capacity 4/6/8; maintenance; AVAILABLE/FULL derived; trash/restore; Room snapshots.

**Kiểm tra:** Hierarchy/codes unique including deleted; gender most-specific non-null eligibility; status derive; maintenance exclusion; block delete occupied/parent with active children; restore conflict.

**Nghiệm thu:** Không overbook khi sửa; AVAILABLE/FULL không là trạng thái nguồn độc lập; maintenance không cấp phòng. **Tiếp theo:** Task 09.

### Task 08 — Kỳ lưu trú và biểu phí
**Owner:** A. **Depends on:** 03–05. **Song song:** Task 07.

**Files:** Create `backend/app/modules/periods/{routes,schemas,service,repository}.py`, `backend/tests/services/test_periods.py`, `backend/tests/api/test_periods_api.py`.

**Mục tiêu/kết quả:** Manager/Admin cấu hình ngày kỳ, room total price, fixed water fee/student, due dates, electricity tariff effective per month; đăng ký được khi kỳ đang diễn ra.

**Kiểm tra:** Date and nonnegative price validation; one tariff/room/month; tariff starts next month; sửa giá phòng/nước không âm thầm đổi invoices đã phát hành.

**Nghiệm thu:** Due date do Manager đặt; room/water fixed during period; mid-period registration allowed. **Tiếp theo:** Task 09.

### Task 09 — Application review, allocation và approval atomic
**Owner:** A; **Pair:** B. **Depends on:** 05–08.

**Files:** Create `backend/app/modules/applications/{routes,schemas,service,repository,allocation}.py`, `backend/tests/services/{test_applications,test_room_allocation}.py`, `backend/tests/api/test_applications_api.py`.

**Mục tiêu/kết quả:** States PENDING/UNDER_REVIEW/APPROVED/REJECTED/CANCELLED; 1 active app/student/period; review/reject reason/cancel preapproval; manager chọn phòng. Approve tạo reservation, contract PENDING_PAYMENT từ ngày duyệt, initial invoices, snapshots/audit trong một transaction.

**Kiểm tra:** Same gender; preference zone→floor→room; desired capacity preferred but other capacity permitted; no eligible room→reject with reason; duplicate active; mid-period; concurrent last-bed race; injected snapshot/audit error rollback.

**Nghiệm thu:** Không overbooking; reservation tính capacity và residency; sau 7 ngày chưa thanh toán chỉ actionable, không tự hủy; create all or none. **Tiếp theo:** Tasks 10/11.

## Wave 4 — Hợp đồng, hóa đơn và modules

### Task 10 — Contract, transfer, checkout/termination
**Owner:** A; **Pair:** B. **Depends on:** 09; adjustment interface thống nhất với 11 trước transfer refund.

**Files:** Create `backend/app/modules/contracts/{routes,schemas,service,repository,transfer_service,checkout_service}.py`, `backend/tests/services/{test_contracts,test_transfers,test_checkout}.py`, `backend/tests/api/test_contracts_api.py`.

**Mục tiêu/kết quả:** Transfer request Manager duyệt/từ chối; khi duyệt đổi room_stay/contract và ghi CHARGE/REFUND adjustment theo ngày còn lại atomically. Early checkout chỉ được Manager xác nhận/in-person; công thức hoàn tiền phòng = tiền phòng đã thu × ngày còn lại ÷ (ngày kết thúc kỳ − ngày duyệt); nước/phí không hoàn; chốt điện. Manager kết thúc vì hết hạn/vi phạm (lý do/ngày hiệu lực). Manager xác nhận hủy sau 7 ngày unpaid.

**Kiểm tra:** Không đổi phòng trước duyệt; gender/capacity; proration/date edges; no overlap; manager required; reason required; day-7 confirmation; release capacity only on confirm; rollback.

**Nghiệm thu:** Contract timeline nhất quán; adjustment không xóa payment; room capacity giải phóng sau xác nhận. **Tiếp theo:** Task 11/12.

### Task 11 — Invoice generation, meter và điện
**Owner:** A. **Depends on:** 08, 09, 03.

**Files:** Create `backend/app/modules/billing/{routes,schemas,invoice_service,meter_service,repository,calculations}.py`, `backend/tests/services/{test_invoices,test_electricity}.py`, `backend/tests/api/test_billing_api.py`.

**Mục tiêu/kết quả:** Rent/student = common room-period total ÷ max capacity; fixed water/student/period; electricity room/month=(end−start)×tariff snapshot; resident snapshot includes reservation and stay overlap; single room representative pays full room invoice.

**Kiểm tra:** Formula/rounding, zero use, meter end >= start, one bill/month, tariff month boundary, resident overlap boundaries, no per-person debt.

**Nghiệm thu:** Decimal/Numeric calculation and rounding documented; meter/bill/residents atomic. **Tiếp theo:** Task 12.

### Task 12 — Full manual payments và restrictions
**Owner:** A. **Depends on:** 11, 04.

**Files:** Create `backend/app/modules/payments/{routes,schemas,service,repository,restriction_service}.py`, `backend/tests/services/{test_payments,test_registration_restrictions}.py`, `backend/tests/api/test_payments_api.py`.

**Mục tiêu/kết quả:** Manager records paid_at only, full invoice amount, no partial/method. Paid state/payment event atomic. Overdue room electricity restricts all captured residents; payment alone does not release; Manager confirms release.

**Kiểm tra:** Full-only, duplicate payment denied, status/event/audit consistency, failure rollback, all residents affected/nonresidents unaffected, explicit release actor/time.

**Nghiệm thu:** Payment append-only; restriction history auditable. **Tiếp theo:** Task 15/16.

### Task 13 — Incidents và event transitions
**Owner:** A; **Frontend:** B Task 22. **Depends on:** 05, 04.

**Files:** Create `backend/app/modules/incidents/{routes,schemas,service,repository}.py`, `backend/tests/services/test_incidents.py`, `backend/tests/api/test_incidents_api.py`.

**Mục tiêu/kết quả:** SUBMITTED→RECEIVED→IN_PROGRESS→RESOLVED→CLOSED; student submit/view/close own; manager/admin update; append-only incident_events.

**Kiểm tra:** Valid/invalid transitions, ownership, student closure, CLOSED terminal, event actor and atomicity.

**Nghiệm thu:** Every transition immutable; no incident soft delete; repeat issue means new report. **Song song:** Task 14.

### Task 14 — Announcements
**Owner:** A; **Frontend:** B Task 22. **Depends on:** 05, 03. **Song song:** Task 13.

**Files:** Create `backend/app/modules/announcements/{routes,schemas,service,repository}.py`, `backend/tests/services/test_announcements.py`, `backend/tests/api/test_announcements_api.py`.

**Mục tiêu/kết quả:** Admin/Manager draft/publish/archive notices toàn sinh viên; student đọc và ghi read state.

**Kiểm tra:** Role, published visibility, read-state idempotency, author attribution.

**Nghiệm thu:** In-app only, không email. **Tiếp theo:** Task 15.

### Task 15 — Version history, restore và trash API
**Owner:** A; **Pair:** B. **Depends on:** 04, 06, 07, 09–12.

**Files:** Create `backend/app/modules/history/{routes,schemas,service,repository}.py`, `backend/app/modules/trash/{routes,service}.py`, `backend/tests/api/{test_history_api,test_trash_api}.py`.

**Mục tiêu/kết quả:** Admin/Manager list/read/restore snapshots của đúng năm entities; restore thành version mới; list/restore soft-deleted master data; kiểm tra constraints và phạm vi.

**Kiểm tra:** Allowlist types; version monotonic/source reason; không xóa payment; manager scope; student denied; failed restore rollback; unique/parent/capacity checks.

**Nghiệm thu:** History append-only; PII access-controlled; không làm visual diff. **Tiếp theo:** Tasks 16–17.

## Wave 5 — Dashboard và API

### Task 16 — Dashboard aggregate
**Owner:** A; **Chart validation:** B. **Depends on:** 07–12.

**Files:** Create `backend/app/modules/dashboard/{routes,schemas,service,queries}.py`, `backend/tests/services/test_dashboard.py`, `backend/tests/api/test_dashboard_api.py`.

**Mục tiêu/kết quả:** Metrics theo approved definitions: active/reserved students counted once; reserved+occupied beds/active non-maintenance capacity; remaining-capacity rooms; PAID/UNPAID/OVERDUE; gross full payment sum by paid_at range.

**Kiểm tra:** Hand-calculated fixture per metric; date bounds; maintenance/deleted excluded; role; demo aggregate under 2s.

**Nghiệm thu:** Values equal expected fixtures; no advanced analytics. **Song song:** Task 17.

### Task 17 — REST contract/error/pagination hardening
**Owner:** A; **Review:** B. **Depends on:** 05–16.

**Files:** Create/update `backend/app/api/{response,validation,pagination,request_context}.py`, `backend/tests/api/{test_error_contract,test_role_matrix}.py`; update `docs/08-api-specification.md` only if clarifying implementation details.

**Mục tiêu/kết quả:** `/api/v1`, JSON errors, pagination/sort/filter, request IDs, CSRF/CORS, actor context, expected_version; endpoints match approved contract.

**Kiểm tra:** 400/401/403/404/409/422/500; role matrix; malformed inputs; no SQL exception/secrets; serialization excludes sensitive fields.

**Nghiệm thu:** Contract frozen with sample requests/responses; frontend dependencies can begin. **Tiếp theo:** Task 18 and UI modules.

## Wave 6 — Frontend tách riêng

### Task 18 — UI shell/API client
**Owner:** B; **API alignment:** A. **Depends on:** Task 02; conventions available, endpoint work follows 17.

**Files:** Create `frontend/index.html`, `frontend/assets/css/app.css`, `frontend/assets/js/{config,api-client,auth-state,router,app}.js`, `frontend/pages/403.html`, `frontend/tests/manual-smoke-checklist.md`.

**Mục tiêu/kết quả:** Independent JS/HTML/CSS/Bootstrap app; API base config, cookie credentials/CSRF, JSON/error handling, role-aware shell, responsive/accessibility basics.

**Kiểm tra:** Static serve; browser API connectivity/auth/error/empty/loading; keyboard navigation; no DB URL/key/secret and no Node tooling.

**Nghiệm thu:** All data via Flask API; hidden UI actions are not treated as security. **Tiếp theo:** Tasks 19–23.

### Task 19 — Auth/profile screens
**Owner:** B. **Depends on:** 18, APIs 05–06/17.

**Files:** Create `frontend/pages/{login,register,profile}.html`, `frontend/assets/js/modules/{auth,profile}.js`, `frontend/tests/acceptance/auth-profile.md`.

**Mục tiêu/kết quả:** Register/login/logout/profile; editable phone/address only.

**Kiểm tra:** Valid/invalid/duplicate registration, session/logout, forbidden field server rejection, responsive form, no PII console logs.

**Nghiệm thu:** No local role escalation; accessible errors. **Song song:** Tasks 20–23 as APIs land.

### Task 20 — Student self-service
**Owner:** B. **Depends on:** 18–19, APIs 09–12/17.

**Files:** Create `frontend/pages/{student-dashboard,applications,contract,invoices}.html`, `frontend/assets/js/modules/{student-dashboard,applications,contract,invoices}.js`, `frontend/tests/acceptance/student-self-service.md`.

**Mục tiêu/kết quả:** Submit/cancel eligible application, view assignment/contract/invoices/payments/restriction, request transfer; no online early checkout/payment.

**Kiểm tra:** Synthetic Student end-to-end; cancel only preapproval; transfer request; own-data only; invoice read-only.

**Nghiệm thu:** UI actions match backend state and permissions; no payment gateway.

### Task 21 — Admin/Manager CRUD and allocation UI
**Owner:** B. **Depends on:** 18, APIs 06–09/15/17.

**Files:** Create `frontend/pages/{students,facilities,periods,applications,trash}.html`, `frontend/assets/js/modules/{students,facilities,periods,application-review,trash}.js`, `frontend/tests/acceptance/manager-operations.md`.

**Mục tiêu/kết quả:** Search/filter master data; configure periods; review/approve/reject with reason and selected room; show eligibility; soft delete/restore.

**Kiểm tra:** Manager/Admin role; capacity preference and gender; no-room rejection; maintenance/full/deleted exclusion; confirm dialogs; stale 409 reload prompt.

**Nghiệm thu:** Manager full building scope; only Admin role management/audit; no automatic room recommendation.

### Task 22 — Manager contract/billing/incident/notice UI
**Owner:** B. **Depends on:** 18, APIs 10–14/17.

**Files:** Create `frontend/pages/{contracts,billing,incidents,announcements}.html`, `frontend/assets/js/modules/{contracts,billing,incidents,announcements}.js`, `frontend/tests/acceptance/manager-workflows.md`.

**Mục tiêu/kết quả:** Confirm transfer/checkout/termination/cancellation; record meter, invoice and full payment date; release restriction; process incident; publish notice.

**Kiểm tra:** Manager browser flow; reason/date validation; 7-day confirmation; server-calculated bill; full-only payment; incident state; student close; notice visibility.

**Nghiệm thu:** UI never overrides server calculation; meaningful confirmations/audit reasons.

### Task 23 — Dashboard/history UI
**Owner:** B. **Depends on:** 18, APIs 15–17.

**Files:** Create `frontend/pages/{dashboard,history}.html`, `frontend/assets/js/modules/{dashboard,history}.js`, `frontend/tests/acceptance/dashboard-history.md`.

**Mục tiêu/kết quả:** Admin/Manager dashboard with date filters/basic charts; view/restore versions. Visual compare remains advanced.

**Kiểm tra:** Metrics match fixtures; loading/empty/error; restore confirmation/reason and new version; Manager denied audit page; Student denied dashboard.

**Nghiệm thu:** No payment/history erasure or visual compare feature.

## Wave 7 — QA, release

### Task 24 — Cross-module integration/regression
**Owner:** A+B. **Depends on:** 17–23.

**Files:** Create `backend/tests/integration/{test_end_to_end_flows,test_transaction_boundaries}.py`, `frontend/tests/acceptance/regression-checklist.md`; update `README.md`.

**Mục tiêu/kết quả:** Signup→approval→invoice→payment→electricity/restriction; transfer/checkout; incident; restore; dashboard. Critical transaction paths use real test DB semantics.

**Kiểm tra:** `cd backend; pytest -q`; API + frontend against test DB; browser checklist; capacity concurrency and injected failure.

**Nghiệm thu:** FR-01–FR-20 covered; no critical/high defects; evidence attached to PR/release checklist.

### Task 25 — UAT, privacy/security review, fixes
**Owner:** B leads; A backend fixes. **Depends on:** 24.

**Files:** Create `docs/uat-checklist.md`, `docs/security-review.md`; update tests/docs for fixes.

**Mục tiêu/kết quả:** UAT by all three roles; permissions/privacy review and defect closure.

**Kiểm tra:** Synthetic accounts; cross-student access, role escalation, CSRF/CORS, PII logs/output, stale versions, rollback and restore.

**Nghiệm thu:** No blocker/high; remaining issues documented and outside MVP integrity/security constraints.

### Task 26 — Deploy, backup/restore rehearsal and user docs
**Owner:** A deploy; B user/demo. **Depends on:** 25.

**Files:** Create `docs/deployment.md`, `docs/backup-restore.md`, `docs/user-guide.md`, `docs/demo-script.md`; update `README.md`, `.env.example`.

**Mục tiêu/kết quả:** Reproducible setup, Supabase/HTTPS/CORS/secrets/migrations, synthetic seed/demo, logical backup/restore procedure and user guide.

**Kiểm tra:** Fresh setup; migration from empty/previous revision; backup/restore into staging; validate counts, relations, login and dashboard. Never overwrite production for rehearsal.

**Nghiệm thu:** Demo runs with synthetic data; recovery steps documented/measured; acceptance evidence available.
