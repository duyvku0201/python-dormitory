# Thiết kế hệ thống quản lý ký túc xá

**Trạng thái:** Bản nháp để người dùng duyệt. Chưa triển khai mã nguồn.  
**Ngày:** 2026-12-06  
**Đề tài:** Xây dựng website quản lý và giám sát hoạt động ký túc xá sử dụng Flask và Supabase

## 1. Mục tiêu và bối cảnh

Xây dựng hệ thống client-server cho nhóm hai sinh viên, phục vụ Administrator, Dormitory Manager và Student. MVP ưu tiên luồng nội trú, quản lý phòng, hóa đơn thủ công, cùng cơ chế Data Versioning, Soft Delete, Restore, Audit Log, transaction và optimistic locking. Dễ triển khai và giải thích trong đồ án; không dùng Node.js, Prisma hoặc ORM ngoài hệ Python.

Frontend là ứng dụng JavaScript/HTML/CSS/Bootstrap độc lập, gọi REST API của Flask. Backend Flask là nơi duy nhất truy cập PostgreSQL Supabase qua SQLAlchemy. Alembic quản lý schema. Pandas/NumPy/Matplotlib dùng cho tổng hợp và trực quan hóa báo cáo trong backend.

## 2. Phạm vi

### MVP

- Đăng nhập/đăng ký bằng email; tài khoản mới hoạt động ngay với role Student. Không có quên mật khẩu trong MVP. Chỉ Administrator gán role Dormitory Manager.
- Quản lý sinh viên, khu (tương đương tòa nhà), tầng, phòng; lọc/tìm kiếm; trạng thái phòng; Soft Delete/Restore theo điều kiện.
- Đăng ký nội trú, xét duyệt, phân phòng, tạo hợp đồng, chuyển phòng có duyệt, trả phòng trực tiếp và kết thúc hợp đồng.
- Hóa đơn tiền phòng, nước, điện và khoản phí; ghi nhận thanh toán thủ công toàn phần, không tích hợp ngân hàng.
- Phản ánh sự cố, thông báo toàn sinh viên, dashboard cơ bản.
- Version snapshots, lịch sử phiên bản, restore phiên bản thành phiên bản mới, audit append-only, optimistic locking, transaction atomic.
- Test cases và tiêu chí nghiệm thu cho từng luồng MVP (tài liệu, không phải mã test trong giai đoạn này).

### Nâng cao, ngoài MVP

So sánh trực quan hai phiên bản; mặt bằng phòng; đề xuất phòng tự động; cổng thanh toán; xuất Excel/PDF; dashboard nâng cao; email tự động; phân quyền chi tiết từng hành động; backup/PITR tự động nâng cao.

### Ngoài phạm vi theo lựa chọn đã thống nhất

Không thu hồ sơ giấy tờ phức tạp; không xử lý trả phòng sớm online; không có tài khoản nhân viên kỹ thuật; không cho thanh toán từng phần; không cung cấp khôi phục mật khẩu qua email.

## 3. Các quyết định đã thống nhất

1. **Kiến trúc:** Flask REST API và frontend JavaScript/Bootstrap tách riêng; không Node.js. API backend kết nối PostgreSQL Supabase bằng SQLAlchemy.
2. **Tài khoản/hồ sơ:** Khi tự đăng ký, Student nhập email, mật khẩu, student_code, CCCD, full_name, date_of_birth, gender, phone_number, address, faculty, class_name và academic_year. Tài khoản hoạt động ngay; không có kiểm tra giấy tờ/tích hợp danh sách sinh viên. Email, student_code, CCCD phải duy nhất. Không có quên mật khẩu trong MVP.
3. **Vai trò:** Administrator quản lý tài khoản/role, nghiệp vụ toàn hệ thống và xem audit; Dormitory Manager vận hành toàn bộ khu/tầng/phòng, không xem audit; Student chỉ đọc dữ liệu hiện hành của mình, tự sửa số điện thoại/địa chỉ, gửi đăng ký/chuyển phòng/phản ánh và xem thông tin liên quan của mình.
4. **Đăng ký:** Một đơn nội trú đang hiệu lực tối đa mỗi sinh viên/kỳ; đơn REJECTED/CANCELLED có thể nộp lại. Chuyển phòng là luồng riêng. Đơn chỉ dùng profile sẵn có, kỳ lưu trú và sức chứa mong muốn 4/6/8; không thu giấy tờ phức tạp.
5. **Duyệt/phân phòng:** Khi duyệt, phòng được giữ chỗ, hợp đồng và hóa đơn đầu kỳ được tạo, hợp đồng tính từ ngày duyệt. Phải thanh toán trước khi nhận phòng. Sau 7 ngày chưa trả, hệ thống cho biết đủ điều kiện hủy nhưng Dormitory Manager phải xác nhận hủy; khi xác nhận, hợp đồng và đơn thành CANCELLED, phòng được giải phóng.
6. **Phòng:** Khu > tầng > phòng. Chỉ sinh viên cùng giới tính ở chung phòng. Ưu tiên khu phù hợp giới tính, rồi tầng, cuối cùng phòng. Có thể chọn sức chứa khác nguyện vọng, không cần sinh viên chấp thuận; ưu tiên 4/6/8 như yêu cầu nếu còn chỗ. Không tìm được phòng cùng giới tính thì từ chối và lưu lý do.
7. **Chuyển phòng:** Sinh viên yêu cầu; Manager duyệt; có hiệu lực và cập nhật hợp đồng ngay khi duyệt; có thể chuyển tới phòng còn chỗ nhưng không được khác giới. Chênh lệch phần tiền sinh viên chịu (giá phòng chia sức chứa tối đa) tính theo số ngày còn lại, thu thêm hoặc hoàn lại.
8. **Kết thúc lưu trú:** Trả phòng sớm thực hiện trực tiếp. Manager xác nhận trả phòng/kết thúc hợp đồng; có thể chấm dứt vì hết hạn hoặc vi phạm. Vi phạm cần lý do và ngày hiệu lực. Tiền phòng hoàn theo số ngày còn lại; nước và phí đầu kỳ không hoàn; điện chốt bằng chỉ số công tơ lúc trả.
9. **Giá và thanh toán:** Mọi phòng dùng cùng một giá phòng/kỳ; phần mỗi sinh viên chịu chia theo sức chứa tối đa. Nước là phí cố định mỗi sinh viên/kỳ, giống nhau mọi khu/phòng. Hai mức này không đổi giữa kỳ. Điện tính riêng theo phòng/tháng, một giá/kWh, chỉ số đầu/cuối do Manager nhập; đổi giá điện chỉ từ tháng sau. Tiền phòng/nước/phí thu đủ đầu kỳ; điện thu hàng tháng. Không partial payment. Chỉ Dormitory Manager ghi nhận payment date; không lưu phương thức. Hạn thanh toán do Manager đặt khi tạo hóa đơn; hợp đồng đầu kỳ có ngưỡng xử lý hủy 7 ngày.
10. **Công nợ điện:** Hóa đơn điện gắn phòng/tháng, không gán nợ cá nhân. Hóa đơn chưa thanh toán quá hạn có thể cảnh báo/hạn chế đăng ký kỳ sau cho tất cả sinh viên lưu trú trong tháng đó. Sau khi trả, Manager xác nhận gỡ hạn chế.
11. **Sự cố:** SUBMITTED > RECEIVED > IN_PROGRESS > RESOLVED > CLOSED. Manager hoặc Administrator cập nhật; Student có thể tự đóng phản ánh. CLOSED không mở lại; sự cố tái diễn gửi mới.
12. **Thông báo/dashboard:** Administrator và Manager tạo thông báo gửi toàn bộ sinh viên; hai role này xem dashboard tổng hợp.
13. **Versioning:** Snapshot JSONB chỉ cho Student profile, Room, Application, Contract, Invoice. Payment, incident transitions và các mutable entity ngoài phạm vi snapshot có audit/event history append-only. Mọi thay đổi lưu actor, timestamp, reason và audit event cùng transaction. Admin và Manager xem/restore các snapshot; Student chỉ xem dữ liệu hiện hành của mình.
14. **Soft delete:** Trash dành cho user/student master, khu, tầng, phòng. Không xóa mềm giao dịch (application, contract, invoice, payment, incident); xử lý bằng status/void/adjustment và audit. Không xóa Student có hợp đồng hiệu lực; không xóa Room có người/hợp đồng; không xóa Khu/Tầng khi có phòng hoạt động bên dưới. Mã định danh vẫn unique kể cả đã xóa mềm; restore phải kiểm tra ràng buộc.
15. **Đồng thời:** Optimistic locking; nếu client gửi version cũ thì từ chối cập nhật, yêu cầu tải lại. Thay đổi bản ghi hiện hành, snapshot (nếu thuộc phạm vi versioning) và audit nằm trong một transaction; lỗi thì rollback tất cả.

## 4. Functional Requirements

| ID | Yêu cầu |
|---|---|
| FR-01 | Tạo tài khoản bằng email/mật khẩu; profile gồm mã SV, CCCD, họ tên, ngày sinh, giới tính, điện thoại, địa chỉ, khoa, lớp, khóa. Mã SV và CCCD duy nhất. |
| FR-02 | Đăng nhập/đăng xuất; role mặc định Student; chỉ Admin nâng role thành Manager. |
| FR-03 | Quản lý hồ sơ sinh viên; Student chỉ tự sửa điện thoại/địa chỉ. Manager/Admin CRUD trong phạm vi được cấp. |
| FR-04 | Quản lý Khu/Tầng/Phòng; capacity 4/6/8; gender designation và trạng thái. AVAILABLE/FULL tự tính; Manager có thể đặt MAINTENANCE. |
| FR-05 | Manager thiết lập kỳ có ngày bắt đầu/kết thúc và giá; sinh viên đăng ký bất kỳ lúc nào trong kỳ nếu còn chỗ. |
| FR-06 | Đơn trạng thái PENDING, UNDER_REVIEW, APPROVED, REJECTED, CANCELLED; từ chối có lý do; một đơn active mỗi student/kỳ. |
| FR-07 | Manager duyệt và chọn phòng; không xếp khác giới; không còn phòng hợp lệ thì từ chối có lý do. Duyệt tạo hợp đồng và hóa đơn, giữ chỗ. |
| FR-08 | Hợp đồng, hóa đơn đầu kỳ; unpaid 7 ngày thì Manager được nhắc xác nhận hủy; xác nhận hủy contract + application và giải phóng chỗ. |
| FR-09 | Yêu cầu chuyển phòng được Manager duyệt; cập nhật contract, đóng assignment cũ/mở assignment mới, tạo adjustment chênh lệch theo ngày còn lại. |
| FR-10 | Trả phòng sớm trực tiếp; Manager ghi nhận ngày hiệu lực, tính hoàn tiền phòng, chốt điện, kết thúc hợp đồng. Hết hạn cần Manager xác nhận. |
| FR-11 | Hóa đơn phòng/nước/phí đầu kỳ thu đủ một lần; hóa đơn điện mỗi phòng/tháng theo chênh lệch công tơ × đơn giá. |
| FR-12 | Dormitory Manager ghi nhận thanh toán toàn phần và ngày thanh toán. Hạn thanh toán được Manager nhập. |
| FR-13 | Theo dõi nợ phòng/tháng; tạo hạn chế đăng ký cho mọi cư dân có overlap tháng đó; Manager xác nhận gỡ sau khi thanh toán. |
| FR-14 | Incident statuses/events, Student tạo/đóng của mình; Manager/Admin xử lý và đóng. |
| FR-15 | Thông báo toàn sinh viên; dashboard: số SV có contract active hoặc giữ chỗ; fill rate gồm reservations trên tổng capacity phòng hoạt động (loại MAINTENANCE); phòng trống là phòng còn sức chứa; thanh toán PAID/UNPAID/OVERDUE; tổng đã thu theo `paid_at` trong date range. |
| FR-16 | Xem lịch sử phiên bản, diff hai version trong API (UI so sánh trực quan là nâng cao), restore thành version mới. |
| FR-17 | Trash/restore cho master records phù hợp; validate business constraints. |
| FR-18 | Audit append-only; chỉ Admin đọc; không có API sửa/xóa. |
| FR-19 | Tìm kiếm/lọc cơ bản trên sinh viên, phòng, đơn, hóa đơn, incident. |
| FR-20 | Mỗi MVP flow có acceptance/test cases; concurrency và rollback được kiểm tra. |

## 5. Non-functional Requirements

- **NFR-01 Bảo mật:** password hash mạnh; HTTPS; secrets chỉ ở backend environment; kiểm tra role/ownership trên mọi API; validate input; prepared statements/ORM; CSRF nếu dùng cookie auth; rate-limit đăng nhập ở backend/reverse proxy nếu khả thi.
- **NFR-02 Riêng tư:** CCCD, ngày sinh, contact chỉ trả cho role có quyền; Student chỉ xem profile của mình; không đưa secret/CCCD đầy đủ vào logs.
- **NFR-03 Toàn vẹn:** FK, unique, check, transaction; không hard delete record nghiệp vụ quan trọng.
- **NFR-04 Tính nhất quán lịch sử:** snapshot, bản hiện hành và audit cùng commit; không có version gap hoặc audit thiếu.
- **NFR-05 Đồng thời:** tất cả update đường nghiệp vụ truyền `expected_version`; stale update nhận HTTP 409.
- **NFR-06 Dễ bảo trì:** modular Flask backend, REST JSON, Alembic migration có review; frontend vanilla JavaScript/Bootstrap; không thêm Node toolchain.
- **NFR-07 Khả dụng đồ án:** hướng dẫn setup, migration, seed dữ liệu demo, chạy locally, deploy và restore.
- **NFR-08 Khả năng kiểm thử:** service-level tests cho business transactions; API tests role/ownership; DB tests constraints/concurrency.
- **NFR-09 Hiệu năng:** index mọi FK/filter keys; pagination cho danh sách; dashboard aggregate theo truy vấn có index; target đồ án <2s cho list/dashboard trên dataset demo (đo ở môi trường demo, không cam kết production scale).

## 6. Actor và quyền

| Hành động | Administrator | Dormitory Manager | Student |
|---|---:|---:|---:|
| Gán/nâng role, quản lý tài khoản | Có | Không | Không |
| CRUD vận hành ký túc xá/sinh viên/khu/phòng | Có | Có, toàn bộ khu | Chỉ sửa phone/address của mình |
| Đăng ký, xem, hủy đơn trước duyệt | Không thay mặt Student nếu không cần xử lý | Duyệt/từ chối | Có, dữ liệu của mình |
| Duyệt/xếp/chuyển phòng/trả phòng | Có | Có | Gửi yêu cầu chuyển; trả sớm trực tiếp |
| Tạo/cấu hình invoice và giá | Có | Có | Xem invoice/payment của mình |
| Ghi nhận payment | Không | Có | Không |
| Xử lý incident | Có | Có | Tạo/xem/đóng incident của mình |
| Thông báo/dashboard | Có | Có | Xem thông báo; không xem dashboard tổng |
| Xem/restore version | Có | Có | Không; chỉ xem current own data |
| Restore soft-deleted data | Tất cả | Dữ liệu nghiệp vụ toàn khu ký túc xá | Không |
| Đọc Audit Log | Có | Không | Không |

Audit log ghi cả actor Admin/Manager/Student/System; chỉ Admin truy cập API đọc. Hạn chế đăng ký do công nợ áp dụng trên sinh viên liên quan, không phải quyền sửa công nợ cá nhân.

## 7. Use Case Diagram

```mermaid
flowchart LR
  S[Student] --> U1((Đăng ký/đăng nhập))
  S --> U2((Gửi đơn nội trú))
  S --> U3((Xem dữ liệu của mình))
  S --> U4((Gửi yêu cầu chuyển phòng))
  S --> U5((Gửi/đóng phản ánh))
  S --> U6((Sửa phone/address))
  M[Dormitory Manager] --> U7((Duyệt và xếp phòng))
  M --> U8((Quản lý phòng/hợp đồng))
  M --> U9((Lập hóa đơn/ghi nhận thanh toán))
  M --> U10((Xử lý phản ánh/thông báo))
  M --> U11((Version history/restore))
  A[Administrator] --> U12((Quản lý role/tài khoản))
  A --> U13((Xem Audit Log))
  A --> U14((Dashboard và cấu hình))
  A --> U7
  A --> U8
  A --> U9
  A --> U10
```

## 8. Kiến trúc Client-Server

```mermaid
flowchart LR
  Browser[JavaScript + HTML/CSS/Bootstrap SPA] -->|HTTPS REST JSON| API[Flask REST API]
  API --> Auth[Authentication / RBAC / ownership]
  API --> Services[Business services]
  Services --> ORM[SQLAlchemy ORM]
  ORM --> DB[(Supabase PostgreSQL)]
  Services --> Reports[Pandas / NumPy / Matplotlib]
  DB --> Migrations[Alembic migrations]
  Services --> Hist[Version snapshots + Audit events]
```

### Backend module boundaries

`auth/accounts`, `students`, `facilities`, `periods`, `applications`, `contracts/room_assignments`, `billing/payments`, `incidents`, `announcements`, `dashboard/reports`, `history/audit`. Mỗi route chỉ xác thực/validate/serialize; service thực hiện nghiệp vụ; repository/SQLAlchemy quản lý query. Không để route cập nhật trực tiếp ORM object mà bỏ qua snapshot/audit.

### API authentication

Thiết kế mặc định dùng cookie session `Secure`, `HttpOnly`, `SameSite` và CSRF token vì frontend tách riêng. Chỉ cho phép origin frontend đã cấu hình qua CORS; không mở wildcard kèm credentials. Nếu demo cần khác origin, dùng allowlist chính xác và bật credentials. Password hash không reversible; account lock/rate controls đơn giản. Không quên mật khẩu trong MVP.

Frontend không kết nối Supabase Data API và không chứa database password/service key. Flask giữ secret ở server. Khi deploy cross-origin, CORS allowlist, cookie domain/SameSite/Secure và CSRF phải khớp; phương án đơn giản cho demo là deploy cùng site/subdomain tin cậy.

## 9. Luồng nghiệp vụ chính

### 9.1 Đăng ký nội trú và duyệt

1. Student chọn kỳ đang diễn ra và sức chứa mong muốn 4/6/8; profile tự lấy từ tài khoản.
2. Hệ thống kiểm tra không có đơn hiệu lực khác trong kỳ và không có registration restriction.
3. Tạo PENDING; Manager chuyển UNDER_REVIEW.
4. Manager chọn phòng còn chỗ, không MAINTENANCE, không khác giới; ưu tiên khu, tầng, phòng theo gender designation; sức chứa khác có thể được chọn. Nếu không có phòng hợp lệ, REJECTED + reason.
5. Khi approve, trong cùng transaction: khóa/kiểm tra capacity, tạo application APPROVED, contract PENDING_PAYMENT bắt đầu ngày duyệt, room assignment reservation, rent/water/fee invoices, snapshots, audit. Reservation chiếm sức chứa và được tính là người lưu trú khi lập hóa đơn điện, kể cả khi chưa thanh toán.
6. Student thanh toán đủ trước khi nhận phòng. Manager ghi nhận ngày thanh toán; hệ thống cho phép nhận phòng sau đó. Thời gian hợp đồng và việc tính cư trú cho hóa đơn điện vẫn bắt đầu từ ngày duyệt.
7. Tại ngày duyệt + 7 ngày chưa đủ tiền, hệ thống hiển thị cần xử lý hủy; Manager xác nhận. Transaction cập nhật contract/application CANCELLED, assignment giải phóng, invoices void/cancel theo trạng thái, version+audit.

### 9.2 Chuyển phòng

Student tạo transfer request. Manager duyệt và hệ thống kiểm tra giới tính/sức chứa/trạng thái. Cùng transaction đóng assignment cũ, mở assignment mới, cập nhật contract/version, tạo khoản điều chỉnh/hoàn phần chênh lệch tiền phòng theo ngày còn lại, audit. Chỉ thực hiện khi version hiện hành khớp.

### 9.3 Hóa đơn và trả phòng

Mọi phòng dùng cùng một giá phòng/kỳ; phần tiền của mỗi sinh viên = giá phòng/kỳ ÷ capacity tối đa. Water = đơn giá cố định/sinh viên/kỳ. Electric room invoice = (end_reading - start_reading) × unit_price. Tháng có đúng một đơn giá; đơn giá mới bắt đầu tháng kế tiếp.

Hóa đơn rent/water/fees tạo lúc duyệt, hạn thanh toán đặt bởi Manager nhưng contract có ngưỡng xử lý 7 ngày. Điện tạo tháng, gắn room_id/month; một sinh viên đại diện trả toàn hóa đơn phòng nhưng hệ thống chỉ ghi invoice/payment ở cấp phòng, không chia tiền hoặc ghi nợ cho cá nhân. Snapshot danh sách cư dân/được xếp ở phòng có overlap tháng (kể cả đang reservation) để nếu bill quá hạn thì tạo registration restriction cho tất cả. Manager ghi payment toàn phần và ngày; sau khi thanh toán Manager xác nhận gỡ restriction.

Khi trả sớm, Manager nhập ngày hiệu lực sau tiếp nhận trực tiếp. Refund rent = rent đã thu × số ngày còn lại / (ngày duyệt đến ngày kết thúc kỳ); nước/phí đầu kỳ không hoàn; điện chốt theo công tơ khi trả. Kỳ hạn hết không tự đóng: Manager xác nhận checkout/contract completion.

### 9.4 Phản ánh và thông báo

Incident transitions: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Manager/Admin ghi event; Student có thể đóng phản ánh của mình nếu không cần nữa. Không reopen CLOSED. Thông báo do Admin/Manager tạo và gửi toàn sinh viên; delivery trong web app, không email.

## 10. ERD (logic)

```mermaid
erDiagram
  USER_ACCOUNT ||--o| STUDENT : owns
  ZONE ||--o{ FLOOR : contains
  FLOOR ||--o{ ROOM : contains
  STUDENT ||--o{ APPLICATION : submits
  STAY_PERIOD ||--o{ APPLICATION : targets
  APPLICATION ||--o| CONTRACT : creates
  STUDENT ||--o{ CONTRACT : signs
  CONTRACT ||--o{ ROOM_STAY : assigned
  ROOM ||--o{ ROOM_STAY : hosts
  CONTRACT ||--o{ INVOICE : billed
  ROOM ||--o{ INVOICE : electricity
  INVOICE ||--o{ PAYMENT_EVENT : settled_by
  INVOICE ||--o{ FINANCIAL_ADJUSTMENT : adjusted_by
  INVOICE ||--o{ FINANCIAL_ADJUSTMENT : adjusted_by
  INVOICE ||--o{ BILL_RESIDENT : affects
  STUDENT ||--o{ BILL_RESIDENT : was_present
  ROOM ||--o{ METER_READING : measures
  STUDENT ||--o{ INCIDENT : reports
  INCIDENT ||--o{ INCIDENT_EVENT : history
  USER_ACCOUNT ||--o{ ANNOUNCEMENT : authors
  ANNOUNCEMENT ||--o{ ANNOUNCEMENT_READ : read_state
  STUDENT ||--o{ ANNOUNCEMENT_READ : reads
  USER_ACCOUNT ||--o{ AUDIT_EVENT : acts
  AUDIT_EVENT ||--o{ ENTITY_VERSION : references
```

### Entity responsibilities

| Table | Responsibility | Versioning / delete |
|---|---|---|
| `user_accounts` | email, password_hash, role, status, session invalidation | Soft delete; audit history only |
| `students` | student_code, CCCD, demographics, contact, faculty/class/year | JSONB version; soft delete only no active contract |
| `zones`, `floors`, `rooms` | facility hierarchy, gender designation, capacity, status | Room version; zone/floor audit history; soft delete under constraints |
| `stay_periods` | period start/end, registration availability, common room/water/electric tariffs | status + audit history; no JSON snapshot |
| `electricity_tariffs` | fixed monthly unit price effective from a calendar month | append-only price history + audit |
| `applications` | application status, desired capacity, reject reason | JSONB version; never soft delete |
| `contracts` | status, effective dates, student and assigned room snapshot/current state | JSONB version; never soft delete |
| `room_stays` | time intervals for room occupancy/reservation and move history | close interval with append-only event + audit; no hard delete or JSON snapshot |
| `invoices` | student or room-level charge, period, amount, due date, status | JSONB version; void/correct, not soft delete |
| `meter_readings` | room/month starting and ending readings, unit price snapshot | append-only per billing period; correction via audit event/new adjustment |
| `payment_events` | one full payment, amount and `paid_at`, recorded_by Manager | append-only; no method field; no partial payment |
| `financial_adjustments` | contract/invoice charge or refund, amount, reason, settlement status/date | append-only adjustment ledger; not part of gross collections |
| `bill_residents` | snapshot of residents overlapping room/month bill; used only to apply group restriction | append-only snapshot; not individual debt |
| `registration_restrictions` | student, source room bill, active/released, confirmed by Manager | append-only state changes/audit |
| `incidents`, `incident_events` | current state + immutable transition history | never soft delete |
| `announcements`, `announcement_reads` | in-app global notice and per-student read marker | status (`DRAFT/PUBLISHED/ARCHIVED`) + audit; read markers retained |
| `entity_versions` | version number, entity/table/id, JSONB snapshot, actor, timestamp, reason | append-only for Student, Room, Application, Contract, Invoice only |
| `audit_events` | action, actor, entity, before/after version, details, timestamp | append-only, read only to Admin |

### Schema constraints

- UUID primary keys for entities; `student_code` unique; `cccd` unique; email unique case-insensitively; room code unique within floor; floor code unique within zone. Unique keys remain occupied for soft-deleted records.
- FK with `ON DELETE RESTRICT`; application code must never hard delete business entities. All relevant tables include `created_at`, `updated_at`, and `version_id NOT NULL` for mutable current records.
- Soft-delete tables include `is_deleted NOT NULL DEFAULT false`, `deleted_at`, `deleted_by`; check that deleted_at/deleted_by are populated only when deleted.
- Room `capacity IN (4,6,8)`; occupancy/reservations <= capacity, enforced transactionally (aggregate count cannot be a simple CHECK constraint); meter end >= start; invoice amount >= 0; billing month unique per room and invoice type.
- One active application per `(student_id, stay_period_id)` using a partial unique index across active statuses PENDING/UNDER_REVIEW/APPROVED. Reapplication allowed after REJECTED/CANCELLED.
- One current room_stay per active contract; interval end > start; one electricity invoice per room/month; one payment event per invoice in MVP.
- Financial adjustment events are separate rows; payment events remain immutable and dashboard total-collected does not subtract refunds.
- `invoice` payer XOR: either `student_id` for rent/water/fees, or `room_id` for electricity; database CHECK ensures exactly one target. Paid invoice has `paid_at`; unpaid has null `paid_at`.
- Index FK and frequent filters: `student_code`, `email`, `room(zone_id,floor_id,status)`, `application(status,period_id)`, `contract(student_id,status)`, `invoice(status,due_date,period)`, `audit(entity_type,entity_id,created_at)`, version lookup `(entity_type,entity_id,version_no)`.
- Use NUMERIC(12,2) for currency, integer kWh, timezone-aware timestamps, `DATE` for period boundaries; store JSON snapshots with a schema version/key and avoid secrets/CCCD unless needed.

## 11. Data Versioning, Soft Delete, Audit, Transactions

### Current record vs snapshot vs audit event

- **Current record:** mutable operational state returned by ordinary API reads.
- **Historical snapshot:** complete business-safe JSONB representation after each successful change, numbered monotonically per `(entity_type, entity_id)`; initial creation is version 1. A successful update creates exactly one next version. Restore reads an old snapshot but applies it as a new change/version; it never rewrites/deletes old versions.
- **Audit event:** who did what, when, to which record; reason; previous/new version; compact change detail. It is an event ledger, not a current row and not a substitute for the full snapshot.

### Transaction service algorithm

1. Load current row and verify permission/ownership and business preconditions.
2. Verify `expected_version`; ORM `version_id_col` checks stale writes during flush.
3. Begin transaction; capture normalized before state.
4. Apply mutation and increment current `version_id` where the entity supports snapshot versioning.
5. For the five versioned entity types, insert next `entity_versions` row. For all mutable entities, insert `audit_events` row; append-only event tables record state transitions.
6. Commit once. Any validation, constraint, version, snapshot, or audit failure rolls back all operations.
7. Return updated row and `version_id`; stale conflict maps to HTTP 409 with current version metadata, no implicit overwrite.

Batch updates that bypass ORM row version checks are prohibited for versioned entities; bulk operations must route through the same service or use compare-and-swap SQL with an explicit expected version. SQLAlchemy documents `version_id_col` as row-level stale-data detection and notes that bulk UPDATE/DELETE bypasses it; service rules account for this ([SQLAlchemy version counters](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

### Restore rules

Soft-deleted records restore only after unique code, active parent, capacity, and FK constraints pass. Restore record and audit occur in one transaction. Historical version restore for a contract/invoice must pass business validation; paid financial events are immutable, and restoring an older invoice cannot erase a payment. Use void/adjustment rather than changing a paid balance. Every restored snapshot becomes a new version with reason `restore from version N`.

## 12. REST API Specification (summary)

Prefix `/api/v1`; JSON; pagination cursor/page+limit; request ids; consistent errors `{error:{code,message,details}}`; `expected_version` on mutable update/restore operations. Auth cookie session; CSRF on state-changing requests; role and ownership enforced server-side.

| Method/path | Purpose | Role |
|---|---|---|
| `POST /auth/register`, `/auth/login`, `POST /auth/logout`, `GET /auth/me` | Account lifecycle | Public/Authenticated |
| `GET/PATCH /students/me` | Student's own profile; patch phone/address only | Student |
| `GET/POST /students`, `GET/PATCH /students/{id}`, `DELETE /students/{id}` | Search/manage; DELETE means soft delete | Admin/Manager |
| `GET/POST /zones`, `/zones/{id}`, nested `/floors`, `/rooms` | Facility CRUD/search/trash | Admin/Manager |
| `GET/POST /periods`, `PATCH /periods/{id}` | Stay periods, rates, open dates | Admin/Manager |
| `POST /applications`, `GET /applications`, `GET /applications/{id}`, `POST /applications/{id}/review`, `/approve`, `/reject`, `/cancel` | Application flow | Student/Admin/Manager by scope |
| `POST /contracts/{id}/transfers`, `POST /transfers/{id}/approve`, `/reject` | Move request | Student; Admin/Manager |
| `POST /contracts/{id}/checkout`, `/terminate`, `/confirm-cancel` | Return/violation/payment-timeout actions | Admin/Manager; early request in person |
| `GET/POST /invoices`, `GET /invoices/{id}`, `POST /invoices/{id}/void`, `/adjust` | Create/view/correct billing | Admin/Manager; Student own read |
| `POST /invoices/{id}/record-payment` | Record full invoice payment date | Dormitory Manager only |
| `POST /rooms/{id}/meter-readings`, `GET /electricity-bills` | Monthly electricity | Admin/Manager |
| `GET /incidents`, `POST /incidents`, `POST /incidents/{id}/transition`, `/close` | Incident lifecycle | Student own; Admin/Manager |
| `GET/POST /announcements`, `POST /announcements/{id}/read` | Global in-app notices | Admin/Manager; Student read |
| `GET /dashboard/summary?from=...&to=...` | Summary metrics; collected amount uses payment dates in range | Admin/Manager |
| `GET /entities/{type}/{id}/versions`, `/versions/{version_no}`, `POST /.../restore` | Version history/restore | Admin/Manager |
| `GET /audit-events` | Immutable audit query/filter | Admin only |
| `GET /trash`, `POST /trash/{type}/{id}/restore` | Soft delete review/restore | Admin; Manager within business scope |

API response never trusts user-supplied actor_id/role; actor comes from authenticated session. Reason is required for administrative edits, rejection, termination, delete/restore, void/adjust and version restore. Student self-service requests use an explicit reason/description where appropriate.

### Error mapping

`400` validation; `401` no session; `403` role/scope; `404` absent or hidden resource; `409` stale version, unique/capacity/active-contract conflict, duplicate active application; `422` invalid state transition; `500` generic error with request id (no SQL detail to user).

## 13. Database Design Review

- **PK/FK:** UUID PK; RESTRICT FKs preserve historical links; don't cascade-delete business data.
- **Unique:** normalized email, student code, CCCD; hierarchy-scoped codes; partial unique active application; room/month electric bill.
- **Check:** capacity enum; positive dates; nonnegative amount; paid timestamp consistency; invoice owner XOR; meter reading monotonic; version no >= 1.
- **Indexes:** FK and common filters; GIN only if JSONB querying is needed (snapshot payload is normally fetched by entity/version key, so no GIN by default).
- **JSONB:** snapshots are immutable full-state payloads with a `snapshot_schema_version`; current searchable fields remain relational. Exclude password hashes, session tokens, secrets. Mask CCCD from broad list APIs.
- **Version number:** transaction locks current entity row (or atomic per-entity counter) before allocating `max(version_no)+1`; unique `(entity_type, entity_id, version_no)` prevents duplicate sequence.
- **Concurrent assignment:** lock/compare room row and occupancy reservation count in one transaction; capacity condition enforced by atomic room reservation counter or serialized row lock, not by a read-then-write check alone. Optimistic lock protects entity edits; capacity allocation uses transaction/row lock because it is a cross-row invariant.
- **Referential integrity:** historical snapshots/audit references are logical identifiers without hard cascade; tables used for money and occupancy retain stable IDs.

### Example scenarios

**Version + rollback:** Manager changes room capacity/status with expected_version=8. Service snapshots v8, updates current to v9, inserts audit. If audit insert violates DB constraint, transaction rolls back room and version, leaving v8 current.  
**Restore:** Student contact/profile v2 is restored by Manager. Service loads v1, checks current business constraints, applies values as v3, retains v1/v2, audits restore source.  
**Optimistic lock:** Two Managers load room v5. A saves and creates v6. B's save with expected_version=5 returns 409 and no snapshot/audit mutation; B reloads and reviews.  
**No overbooking:** Two approvals race for one slot. Room row/capacity lock serializes them; first creates reservation. Second rechecks count and must choose a different eligible room or reject.  
**Electric debt:** Room R bill for April captures residents A/B. If overdue, both receive a registration restriction. Payment is one room-level event; Manager confirms release; history remains.

## 14. Security, Backup, Recovery

### Security

- Flask server is the only database client; browser receives no DB URL or Supabase service secret.
- HTTPS, secure cookie, CSRF, strict CORS origin allowlist, server-side RBAC and per-record ownership checks.
- Passwords stored with standard adaptive password hashing; avoid home-grown crypto. No password reset in MVP.
- Validate and normalize email, CCCD, phone, code, date, monetary and meter values. ORM bound parameters; escape output in UI.
- Audit log endpoint Admin-only; write path service-only; no update/delete route. Keep PII out of audit details where not needed; store field names and masked/redacted before/after for sensitive values.
- Keep secrets in environment/config manager; separate dev/test/prod Supabase projects; rotate demo credentials; least-privilege DB role where supported.

### Backup and recovery proposal

- For a university MVP, take a logical export using Supabase CLI/`pg_dump` before migrations and on a regular schedule; store an encrypted copy outside the active database project; keep versioned Alembic migrations and a seed dataset separately.
- If using a Supabase plan with managed daily backups, verify retention in the Dashboard and use restore to a new/staging project before replacing the active project. On current documentation, daily automated backups apply to Pro/Team/Enterprise; Free projects should export regularly. PITR is a paid add-on. Restores replace the database state and cause downtime; restoring to a new project first preserves current state. See [Supabase Database Backups](https://supabase.com/docs/guides/platform/backups).
- A backup is not proven until restored: periodically restore into a temporary/staging project, run Alembic state check, verify counts/relationships and sample login/report flows, then document recovery time and steps.
- Recovery objectives for MVP: manually set RPO (maximum data loss between exports) to 24 hours and RTO (time to restore) to 1 business day; revise only if deployment needs demand it. PITR/automatic offsite replication are advanced.
- Supabase external Postgres connection uses a direct or pooler URL selected for deployment network; long-running backend can use direct connection where network supports it, or session pooler on IPv4-only networks. Keep SQLAlchemy pool modest; migrations should use the direct connection when available. See [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres) and [pooling guidance](https://supabase.com/docs/guides/database/connecting-to-postgres/connection-pooling-and-limits).

## 15. Test Cases and Acceptance Criteria (requirements only)

1. Register valid Student account; role is Student and account is immediately usable. Duplicate email/student_code/CCCD rejected.
2. Student cannot change role/CCCD/name; can change phone/address only. Student cannot fetch another student's data.
3. Two active applications for same Student/period cannot coexist; rejected/cancelled allows reapplication.
4. Approval chooses same-gender room and reserves capacity. Different requested capacity can be assigned. If no same-gender room, rejection requires reason.
5. Approval atomically creates contract/invoices/reservation/snapshot/audit; forced audit/snapshot failure leaves no partial changes.
6. No receipt before full first-period payment; paid_at saved; 7-day overdue is actionable; confirmation cancels application/contract and releases room; no automatic cancellation before confirmation.
7. Move request cannot change room before Manager approval; approval atomically swaps room stay, updates contract, adjusts prorated fee, updates history/audit.
8. Early checkout refund uses approval-to-period-end denominator; water/fees not refunded; electric closing reading recorded; manager confirms completion.
9. Meter readings require end >= start; bill amount equals delta × fixed price; price change takes effect next month only; one bill per room/month.
10. Overdue room bill restriction applies to all occupants in month; a paid bill alone does not release restriction until Manager confirms.
11. Incident lifecycle rejects invalid transitions; Student closes own; CLOSED cannot reopen; new report can be filed.
12. Student cannot access versions/audit; Manager can view/restore versions but not audit; only Admin reads audit; API cannot mutate/delete audit.
13. Soft delete is blocked by active child/contract; restores fail on duplicate code/inactive parent/capacity conflict and leave all history intact.
14. Stale update returns 409; current row, snapshots, audit remain unchanged. A successful update has exactly one next version and one audit event.
15. Dashboard totals match fixtures: students = active-contract or reserved students; fill rate = active/reserved bed count divided by capacity of non-maintenance rooms; empty rooms = rooms with remaining capacity; payment status = PAID/UNPAID/OVERDUE; total collected = full payment events whose `paid_at` is in the selected date range (gross amount, not net of refunds/adjustments).

## 16. Development Roadmap and Team

### 7 phases

1. **Analysis & System Design:** approve this design; finalize constraints; ERD/API; acceptance criteria.
2. **Project Initialization:** create GitHub repo, branch rules, Flask app skeleton, config, Supabase dev DB, SQLAlchemy/Alembic base, migrations, seed roles.
3. **Backend Development:** auth/roles; facilities/students; application/contract/room assignment; billing; version/audit/soft-delete/restore; incident/announcement/dashboard API.
4. **Frontend Development:** separate vanilla JavaScript/Bootstrap app; auth screens, dashboards, data tables/search, forms, review/assignment, billing, trash/version history.
5. **Data Processing & Visualization:** define aggregate queries; Pandas/NumPy reports; Matplotlib dashboard charts; validate calculations.
6. **Testing & QA:** unit/service/API/DB tests; role matrix; concurrency, rollback, restore, billing fixtures; UAT checklist.
7. **Deployment & Documentation:** configure secrets/CORS/HTTPS, Supabase connection, migrations, backup/restore guide, user guide, demo data, final report.

### Pair allocation

| Phase | Student A – Backend/DB | Student B – Frontend/QA |
|---|---|---|
| 1 | ERD, transaction/versioning/API review | use cases, wireframes, acceptance criteria |
| 2 | Flask config, SQLAlchemy, Alembic, dev DB | Bootstrap shell, JS API client, Git conventions |
| 3 | auth, facilities, enrollment, billing, version/audit | API contract review, fixture/acceptance support, incident/notification integration |
| 4 | API stabilization, serializers, auth/CORS | pages, forms, tables, validation, role-aware navigation |
| 5 | calculations/aggregate endpoints, data checks | charts, filters, dashboard display |
| 6 | DB/service/concurrency tests and fixes | UI/API acceptance scenarios, regression, defect triage |
| 7 | backend deployment and backup/recovery guide | user guide, screenshots, demo script, report |

Both members review PRs. Swap domains for at least one integration task to avoid single-owner risk.

### Git workflow

- `main` contains reviewed/integrated work; short feature branches `feat/<module>-<task>`, `fix/<issue>`; one PR per coherent unit.
- Require one teammate review; migration changes include schema impact and rollback notes; no direct push to `main` after initial setup.
- Merge small PRs frequently; resolve conflicts on feature branch; run acceptance checks before merge; tag `v0.x` milestones and final `v1.0.0` demo.
- Never commit `.env`, passwords, CCCD demo data, or production dumps. Use synthetic fixtures.

## 17. Implementation choices left to builder

- Concrete Flask application factory/package layout and exact endpoint serialization conventions.
- Cookie/session implementation details and session invalidation mechanism.
- Which exact Supabase plan/environment is available; backup retention and exact restore commands depend on it.
- Manager-set due dates for monthly invoices; approval invoice uses the same 7-day cancellation eligibility threshold.
- Gender placement query implementation: candidate rank is area designation first, then floor, then room; room must always match resident gender. If designations conflict, use most specific non-null designation for eligibility and retain the hierarchy as preference. This interpretation should be checked in the design review.
- Contracts/invoices can be version-restored only if business constraints pass; paid financial events are never erased, and corrections use separate adjustment/void events.
- Refunds/transfer differences are proposed as separate financial adjustment records (charge/refund) with a reason and settlement date; the dashboard gross-collection total excludes outgoing refunds.
- Additional fee catalog fields and exact currency precision are configurable design calls; no payment gateway or additional platform is introduced.

## 18. Design approval checklist

- [ ] User approves architecture, ERD, API, versioning/soft-delete/audit rules.
- [ ] User approves secure cookie session + CSRF + strict CORS allowlist as the separate frontend/API authentication pattern.
- [ ] User approves room gender placement interpretation, paid-invoice restore restriction, and separate adjustment ledger for refund/transfer differences.
- [x] Dashboard metrics: active/reserved students; fill rate over non-maintenance capacity; room with remaining capacity counts as available; payments by PAID/UNPAID/OVERDUE; total collected by `paid_at` in selected range.
- [ ] User approves backup RPO/RTO proposal.
- [ ] User confirms docs are ready to be treated as baseline for later implementation.

No Flask application, Python source, dependency installation, database connection or migration is part of this design deliverable.
