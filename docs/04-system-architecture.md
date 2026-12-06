# 04. System Architecture

## 1. Kiến trúc được chọn

Flask REST API và frontend JavaScript/HTML/CSS/Bootstrap tách riêng. Frontend chỉ gọi API; Flask là client duy nhất kết nối PostgreSQL Supabase qua SQLAlchemy. Alembic quản lý schema. Kiến trúc này đáp ứng ranh giới Client–Server đã chọn, dù tăng công việc xác thực/API so với server-rendered app.

```mermaid
flowchart LR
  Browser[Frontend JS + Bootstrap] -->|HTTPS / JSON| API[Flask REST API]
  API --> Auth[Auth + RBAC + ownership]
  API --> Service[Business services]
  Service --> ORM[SQLAlchemy]
  ORM --> DB[(Supabase PostgreSQL)]
  Service --> History[JSONB versions + audit/events]
  Service --> Reports[Pandas / NumPy / Matplotlib]
  Migration[Alembic] --> DB
```

## 2. Backend boundaries

Modules: auth/accounts; students; facilities; periods; applications; contracts/room-stays; billing/payments; incidents; announcements; dashboard/reports; history/audit. Routes validate input and serialize response; service layer owns permission checks, state transitions, transactions, version snapshots and audit. Không có route nào bypass service để cập nhật trực tiếp entity versioned.

## 3. Database connection

Không đưa DB URL/service secrets vào browser. Backend lấy DSN từ environment và dùng TLS. Với persistent backend, chọn direct connection nếu network hỗ trợ; nếu IPv4-only thì chọn Supabase pooler mode phù hợp. Migrations nên dùng direct connection khi khả dụng. Supabase có direct, session pooler và transaction pooler khác nhau về session semantics/IPv4; lựa chọn tùy môi trường deploy ([connection options](https://supabase.com/docs/guides/database/connecting-to-postgres), [pooling limits](https://supabase.com/docs/guides/database/connecting-to-postgres/pooling-and-limits)).

## 4. Security

- HTTPS; secure/HttpOnly/SameSite session cookie; CSRF protection cho state-changing API; CORS allowlist chính xác.
- Password hash; không reset password trong MVP; không tin role/actor_id từ client.
- RBAC + ownership tại mỗi endpoint/service. Student chỉ own data. Manager toàn nghiệp vụ nhưng không audit. Admin-only audit endpoint.
- Validate dữ liệu, dùng ORM bound parameters, escape nội dung UI; che CCCD trong list response/log.
- Secret chỉ lưu backend environment; tách project dev/demo/prod; không commit credentials.

## 5. Transaction/data consistency

Mutations đi qua domain service. Ghi current record, JSONB snapshot (nếu entity versioned), audit, event history, invoice/reservation trong cùng transaction. Optimistic version check dùng `expected_version`; allocation phòng cần row lock/atomic capacity guard vì đây là invariant nhiều bản ghi. Nếu bất kỳ insert/update/check nào lỗi, rollback toàn bộ. `version_id_col` trong SQLAlchemy hỗ trợ phát hiện stale ORM flush; bulk UPDATE/DELETE bỏ qua cơ chế đó nên không dùng cho versioned entities ([SQLAlchemy versioning](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

## 6. Backup và khôi phục

MVP: logical export định kỳ bằng Supabase CLI/`pg_dump`, mã hóa bản ngoài project, export trước migration và giữ Alembic revisions/seed fixtures riêng. Thử restore vào staging/temporary project và kiểm tra quan hệ/counts/flows. Đề xuất RPO 24 giờ và RTO 1 ngày cho demo; cần người dùng phê duyệt.

Backup retention tùy Supabase plan. Tài liệu hiện hành ghi daily backups cho Pro/Team/Enterprise, Free cần export định kỳ; PITR là add-on. Restore thay thế trạng thái database và gây downtime, nên thử vào project mới trước ([Supabase Backups](https://supabase.com/docs/guides/platform/backups)).

## 7. Deployment view

Frontend static site (hoặc served separately), Flask backend trên hosting hỗ trợ Python, Supabase PostgreSQL. Dùng HTTPS, allowlisted frontend origin, environment secrets, migration step có người review và backup trước schema change. Không chọn nhà cung cấp hosting trong thiết kế vì chưa được thống nhất.
