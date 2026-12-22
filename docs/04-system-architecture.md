# 04. Kiến trúc hệ thống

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

## 2. Ranh giới backend

Các module: xác thực/tài khoản; sinh viên; cơ sở vật chất; đợt; đơn đăng ký; hợp đồng/lượt ở; hóa đơn/thanh toán; phản ánh; thông báo; bảng tổng quan/báo cáo; lịch sử/kiểm toán. Route kiểm tra đầu vào và tuần tự hóa phản hồi; tầng service chịu trách nhiệm kiểm tra quyền, chuyển trạng thái, giao dịch, bản chụp phiên bản và kiểm toán. Không có route nào bỏ qua service để cập nhật trực tiếp thực thể có phiên bản.

## 3. Kết nối cơ sở dữ liệu

Không đưa URL DB/bí mật dịch vụ vào trình duyệt. Backend lấy DSN từ môi trường và dùng TLS. Với backend chạy lâu dài, chọn kết nối trực tiếp nếu mạng hỗ trợ; nếu chỉ có IPv4 thì chọn chế độ Supabase pooler phù hợp. Migration nên dùng kết nối trực tiếp khi khả dụng. Supabase có direct, session pooler và transaction pooler khác nhau về ngữ nghĩa session/IPv4; lựa chọn tùy môi trường triển khai ([connection options](https://supabase.com/docs/guides/database/connecting-to-postgres), [pooling limits](https://supabase.com/docs/guides/database/connecting-to-postgres/pooling-and-limits)).

## 4. Bảo mật

- HTTPS; cookie phiên secure/HttpOnly/SameSite; bảo vệ CSRF cho API thay đổi trạng thái; danh sách CORS cho phép chính xác.
- Hash mật khẩu; không đặt lại mật khẩu trong MVP; không tin role/actor_id từ client.
- RBAC + quyền sở hữu tại mỗi endpoint/service. Sinh viên chỉ xem dữ liệu của mình. Người quản lý phụ trách toàn nghiệp vụ nhưng không xem kiểm toán. Endpoint kiểm toán chỉ dành cho quản trị viên.
- Kiểm tra dữ liệu, dùng tham số ràng buộc ORM, escape nội dung UI; che CCCD trong phản hồi danh sách/log.
- Bí mật chỉ lưu trong môi trường backend; tách dự án dev/demo/prod; không commit thông tin xác thực.

## 5. Giao dịch/tính nhất quán dữ liệu

Thay đổi đi qua service nghiệp vụ. Ghi bản ghi hiện tại, bản chụp JSONB (nếu thực thể có phiên bản), kiểm toán, lịch sử sự kiện, hóa đơn/đặt chỗ trong cùng giao dịch. Kiểm tra phiên bản lạc quan dùng `expected_version`; phân phòng cần khóa dòng/bảo vệ sức chứa nguyên tử vì đây là bất biến liên quan nhiều bản ghi. Nếu bất kỳ thao tác thêm/cập nhật/kiểm tra nào lỗi, hoàn tác toàn bộ. `version_id_col` trong SQLAlchemy hỗ trợ phát hiện trạng thái ORM cũ khi flush; UPDATE/DELETE hàng loạt bỏ qua cơ chế đó nên không dùng cho thực thể có phiên bản ([SQLAlchemy versioning](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

## 6. Sao lưu và khôi phục

MVP: xuất bản sao logic định kỳ bằng Supabase CLI/`pg_dump`, mã hóa bản lưu ngoài dự án, xuất trước migration và giữ riêng revision Alembic/dữ liệu kiểm thử seed. Thử khôi phục vào dự án staging/tạm và kiểm tra quan hệ/số lượng/luồng. Đề xuất RPO 24 giờ và RTO 1 ngày cho demo; cần người dùng phê duyệt.

Thời gian lưu bản sao tùy gói Supabase. Tài liệu hiện hành ghi sao lưu hằng ngày cho Pro/Team/Enterprise, Free cần xuất định kỳ; PITR là tiện ích bổ sung. Khôi phục thay thế trạng thái cơ sở dữ liệu và gây gián đoạn, nên thử vào dự án mới trước ([Supabase Backups](https://supabase.com/docs/guides/platform/backups)).

## 7. Mô hình triển khai

Frontend là trang tĩnh (hoặc được phục vụ riêng), backend Flask trên hosting hỗ trợ Python, Supabase PostgreSQL. Dùng HTTPS, origin frontend được phép, bí mật trong môi trường, bước migration có người rà soát và sao lưu trước thay đổi schema. Không chọn nhà cung cấp hosting trong thiết kế vì chưa được thống nhất.
