# Git Workflow — Dormitory Management MVP

## Branches

- `main`: reviewed, integrated, demoable baseline; không push trực tiếp feature sau initial setup.
- Branch ngắn: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>`, `test/<module>`.
- Mỗi PR là một task hoặc thay đổi gắn kết; branch từ `main` mới nhất, merge thường xuyên.
- Ví dụ: `feat/applications-atomic-approval`, `test/electricity-billing`, `docs/uat-checklist`.

## Cộng tác hai thành viên

- A dẫn Flask, DB, migrations, services, API và DB tests.
- B dẫn frontend JavaScript/HTML/CSS/Bootstrap, acceptance scenarios, UAT và user docs.
- Mỗi PR có review của thành viên kia; cả hai review mọi migration và thay đổi approval/transfer/payment/restore.
- Trước UI endpoint, thống nhất route, request/response, status codes, role scope, stale-version semantics; cập nhật `docs/08-api-specification.md` cùng PR.
- Không chỉnh đồng thời cùng migration/shared contract. Migration đã chia sẻ/applied không rewrite; thêm migration sửa tiếp theo.

## Commit

Commit nhỏ, imperative, có prefix nhất quán:

- `feat: add atomic application approval`
- `fix: reject stale room updates`
- `test: cover room-month electricity billing`
- `docs: add deployment runbook`

Không gộp format churn, tính năng không liên quan, secret hoặc dữ liệu thật.

## Pull request checklist

- [ ] Nêu task ID, mục tiêu, phạm vi, dependency đã xong.
- [ ] Giữ kiến trúc được duyệt; thay đổi kiến trúc phải xin duyệt trước implementation.
- [ ] Có test behavior mới/cập nhật; test mục tiêu và suite liên quan pass.
- [ ] Có kiểm quyền/ownership, validation, ngày-tiền, lỗi phù hợp.
- [ ] Mutation nhiều hàng dùng một transaction; snapshot/audit/event atomic; stale write không ghi history.
- [ ] Migration có upgrade test, rollback note, constraint/index review và review của cả hai.
- [ ] Không có `.env`, credentials, CCCD, student data thật, database dump, token hay service key.
- [ ] Docs/API spec/acceptance tests được cập nhật nếu contract đổi.
- [ ] Feedback đã xử lý; checks và manual acceptance evidence đính kèm.

## An toàn migration/database

- Alembic là đường duy nhất đổi schema; migration commit cùng model update và DB tests.
- Test từ DB rỗng; khi phù hợp, test nâng cấp từ revision trước. Downgrade chỉ thử ở DB bỏ được.
- Không sửa migration đã được thành viên khác kéo/chạy; viết corrective migration mới.
- Backup/export trước migration deploy theo `docs/backup-restore.md`; tách dev/test/staging Supabase.
- Chỉ dùng fixture/seed tổng hợp; không copy production vào local/test.

## Merge/release

- Merge qua PR đã review bằng **squash merge**. Cấu hình repository phải cho phép squash merge và tắt merge commit/rebase merge để setting khớp hướng dẫn này.
- Resolve conflict trên feature branch; chạy lại tests bị ảnh hưởng sau rebase/merge.
- Chỉ đánh dấu task plan hoàn tất khi có code, test, acceptance evidence và reviewer approval.
- Tag demo `v0.x` sau phase gate; final MVP tag chỉ sau Tasks 24–26 và acceptance pass.
- Release notes ghi schema revision, config changes, known issues và restore instructions.

## Check tối thiểu theo change

| Change | Check trước merge |
|---|---|
| Python service/API | Target pytest + module suite; role/transaction tests nếu liên quan |
| SQLAlchemy/Alembic | Migration DB sạch + schema constraints + review migration thứ hai |
| Frontend | Browser acceptance theo role, errors/loading/empty, kiểm tra assets không chứa secret |
| Công thức nghiệp vụ | Unit fixture tính tay + integration liên quan invoice/payment/contract |
| Quyền/history | Role matrix, ownership, visibility, stale write và restore |
| Docs/config | Thử fresh setup; quét credentials và thay đổi kiến trúc không được duyệt |
