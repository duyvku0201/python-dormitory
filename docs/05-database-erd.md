# 05. ERD cơ sở dữ liệu

## 1. ERD

```mermaid
erDiagram
  USER_ACCOUNT ||--o| STUDENT : owns
  ZONE ||--o{ FLOOR : contains
  FLOOR ||--o{ ROOM : contains
  STUDENT ||--o{ APPLICATION : submits
  STAY_PERIOD ||--o{ APPLICATION : targets
  APPLICATION ||--o| CONTRACT : creates
  STUDENT ||--o{ CONTRACT : signs
  CONTRACT ||--o{ CONTRACT_TRANSFER : transfer_history
  ROOM ||--o{ CONTRACT_TRANSFER : source
  ROOM ||--o{ CONTRACT_TRANSFER : destination
  CONTRACT ||--o{ ROOM_STAY : assigned
  ROOM ||--o{ ROOM_STAY : hosts
  CONTRACT ||--o{ INVOICE : billed
  ROOM ||--o{ INVOICE : electricity
  INVOICE ||--o{ PAYMENT_EVENT : settled_by
  INVOICE ||--o{ FINANCIAL_ADJUSTMENT : corrected_by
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

## 2. Các bảng

| Bảng | Các cột chính / mục đích | Lịch sử |
|---|---|---|
| `user_accounts` | id, email, password_hash, role, status | xóa mềm + kiểm toán |
| `students` | user_id, student_code, CCCD, name, DOB, gender, phone, address, faculty, class, academic_year | bản chụp JSONB + xóa mềm |
| `zones` | code, name, quy định giới tính, status | kiểm toán; xóa mềm theo ràng buộc |
| `floors` | zone_id, code, quy định giới tính, status | kiểm toán; xóa mềm theo ràng buộc |
| `rooms` | floor_id, code, sức chứa 4/6/8, quy định giới tính, status | bản chụp + xóa mềm theo ràng buộc |
| `stay_periods` | bắt đầu/kết thúc, trạng thái, giá phòng chung, giá nước, giá điện/ngày hiệu lực | chỉ kiểm toán |
| `applications` | sinh viên, đợt, sức chứa mong muốn, trạng thái, lý do từ chối | bản chụp; giữ lại, không xóa |
| `contracts` | sinh viên, đơn, trạng thái, bắt đầu/kết thúc, điều khoản hiện tại | bản chụp; giữ lại, không xóa |
| `contract_transfers` | hợp đồng, phòng nguồn/đích, trạng thái/lý do yêu cầu và quyết định | giữ lịch sử yêu cầu; một yêu cầu đang chờ mỗi hợp đồng |
| `room_stays` | hợp đồng, phòng, bắt đầu/kết thúc, RESERVED/OCCUPIED/ENDED | lịch sử khoảng thời gian + kiểm toán |
| `invoices` | sinh viên hoặc phòng (chỉ một), hợp đồng, loại, tháng/đợt, số tiền, due_date, status, paid_at | bản chụp; hủy/điều chỉnh |
| `meter_readings` | phòng/tháng, kWh đầu/cuối, bản chụp biểu giá | chỉ ghi thêm theo kỳ |
| `payment_events` | hóa đơn, số tiền, paid_at, recorded_by người quản lý | chỉ ghi thêm; không có phương thức thanh toán |
| `financial_adjustments` | hóa đơn/hợp đồng, thu hoặc hoàn tiền, số tiền, lý do, trạng thái/ngày quyết toán | sổ điều chỉnh chỉ ghi thêm |
| `bill_residents` | hóa đơn, sinh viên, thời gian ở phòng trùng kỳ | bản chụp người ở; không ghi nợ cá nhân |
| `registration_restrictions` | sinh viên, hóa đơn nguồn, ACTIVE/RELEASED, người xác nhận/thời gian | lịch sử sự kiện/kiểm toán |
| `incidents` | sinh viên, mô tả, trạng thái hiện tại | lịch sử sự kiện; trạng thái, không có thùng rác |
| `incident_events` | phản ánh, trạng thái trước/sau, người thực hiện, thời gian, ghi chú | chỉ ghi thêm |
| `announcements` | tác giả, nội dung, DRAFT/PUBLISHED/ARCHIVED | chỉ kiểm toán |
| `announcement_reads` | thông báo, sinh viên, read_at | giữ lại |
| `entity_versions` | loại/id thực thể, số phiên bản, bản chụp JSONB, người thực hiện, lý do, created_at | chỉ ghi thêm; chỉ 5 thực thể |
| `audit_events` | người thực hiện, hành động, thực thể/bảng/id, phiên bản trước/mới, thời gian, lý do, chi tiết | chỉ ghi thêm |

## 3. Phác thảo cột PostgreSQL

Mọi khóa chính dùng `UUID`. Mọi dấu thời gian dùng `TIMESTAMPTZ`; ranh giới kỳ và lập hóa đơn dùng `DATE`. Tiền tệ dùng `NUMERIC(12,2)`. Các tên bên dưới là tên schema logic, không phải mã nguồn.

| Bảng | Các cột và kiểu cốt lõi |
|---|---|
| `user_accounts` | `id UUID PK`, `email_normalized VARCHAR(254) UNIQUE`, `password_hash TEXT`, `role VARCHAR(24) CHECK`, `status VARCHAR(16)`, `is_deleted BOOLEAN`, `deleted_at TIMESTAMPTZ`, `deleted_by UUID FK`, `created_at`, `updated_at` |
| `students` | `id UUID PK`, `user_id UUID UNIQUE FK`, `student_code VARCHAR(32) UNIQUE`, `cccd VARCHAR(16) UNIQUE`, `full_name VARCHAR(160)`, `date_of_birth DATE`, `gender VARCHAR(16)`, `phone_number VARCHAR(24)`, `address TEXT`, `faculty VARCHAR(120)`, `class_name VARCHAR(80)`, `academic_year VARCHAR(32)`, `version_id INTEGER`, siêu dữ liệu xóa mềm và dấu thời gian |
| `zones` | `id UUID PK`, `code VARCHAR(24) UNIQUE`, `name VARCHAR(120)`, `gender_designation VARCHAR(16) NULL`, `status VARCHAR(16)`, siêu dữ liệu xóa mềm, dấu thời gian |
| `floors` | `id UUID PK`, `zone_id UUID FK`, `code VARCHAR(24)`, `name VARCHAR(120)`, `gender_designation VARCHAR(16) NULL`, `status VARCHAR(16)`, siêu dữ liệu xóa mềm, dấu thời gian; duy nhất `(zone_id, code)` |
| `rooms` | `id UUID PK`, `floor_id UUID FK`, `code VARCHAR(24)`, `capacity SMALLINT CHECK (4,6,8)`, `gender_designation VARCHAR(16) NULL`, `operational_status VARCHAR(16)` (ACTIVE/MAINTENANCE/INACTIVE), `version_id INTEGER`, siêu dữ liệu xóa mềm, dấu thời gian; duy nhất `(floor_id, code)` |
| `stay_periods` | `id UUID PK`, `name VARCHAR(100)`, `starts_on DATE`, `ends_on DATE`, `status VARCHAR(16)`, `room_total_price NUMERIC(12,2)`, `water_fee_per_student NUMERIC(12,2)`, `created_by UUID FK`, dấu thời gian |
| `electricity_tariffs` | `id UUID PK`, `stay_period_id UUID FK`, `unit_price NUMERIC(12,2)`, `effective_month DATE`, `created_by UUID FK`, `created_at`; duy nhất `(stay_period_id, effective_month)` |
| `applications` | `id UUID PK`, `student_id UUID FK`, `stay_period_id UUID FK`, `desired_capacity SMALLINT`, `status VARCHAR(20)`, `rejection_reason TEXT NULL`, `submitted_at`, `reviewed_by UUID FK NULL`, `reviewed_at NULL`, `version_id INTEGER`, dấu thời gian |
| `contracts` | `id UUID PK`, `application_id UUID UNIQUE FK`, `student_id UUID FK`, `stay_period_id UUID FK`, `current_room_id UUID FK`, `status VARCHAR(24)`, `starts_on DATE` (=ngày duyệt), `ends_on DATE`, `end_reason TEXT NULL`, `version_id INTEGER`, dấu thời gian |
| `contract_transfers` | `id UUID PK`, `contract_id UUID FK`, `from_room_id UUID FK`, `to_room_id UUID FK`, `requested_by UUID FK`, `status VARCHAR(12)` (PENDING/APPROVED/REJECTED), `reason TEXT`, `decision_reason TEXT NULL`, `decided_by UUID FK NULL`, `decided_at TIMESTAMPTZ NULL`, dấu thời gian; một yêu cầu PENDING mỗi hợp đồng |
| `room_stays` | `id UUID PK`, `contract_id UUID FK`, `room_id UUID FK`, `status VARCHAR(16)` (RESERVED/OCCUPIED/ENDED), `starts_on DATE`, `ends_on DATE NULL`, `created_by UUID FK`, `ended_by UUID FK NULL`, dấu thời gian; một lượt ở chưa kết thúc mỗi hợp đồng |
| `invoices` | `id UUID PK`, `contract_id UUID FK NULL`, `student_id UUID FK NULL`, `room_id UUID FK NULL`, `type VARCHAR(20)`, `period_start DATE`, `period_end DATE`, `billing_month DATE NULL`, `amount NUMERIC(12,2)`, `status VARCHAR(12)` (UNPAID/PAID/VOID), `due_at TIMESTAMPTZ`, `paid_at TIMESTAMPTZ NULL`, `version_id INTEGER`, dấu thời gian |
| `meter_readings` | `id UUID PK`, `room_id UUID FK`, `invoice_id UUID UNIQUE FK`, `billing_month DATE`, `start_kwh BIGINT`, `end_kwh BIGINT`, `unit_price NUMERIC(12,2)`, `recorded_by UUID FK`, `created_at`; duy nhất `(room_id, billing_month)` |
| `payment_events` | `id UUID PK`, `invoice_id UUID UNIQUE FK`, `amount NUMERIC(12,2)`, `paid_at TIMESTAMPTZ`, `recorded_by UUID FK` (người quản lý), `created_at` |
| `financial_adjustments` | `id UUID PK`, `invoice_id UUID FK NULL`, `contract_id UUID FK`, `kind VARCHAR(12)` (CHARGE/REFUND), `amount NUMERIC(12,2)`, `reason TEXT`, `status VARCHAR(12)` (PENDING/SETTLED), `created_by UUID FK`, `settled_at TIMESTAMPTZ NULL`, `settled_by UUID FK NULL`, `created_at` |
| `bill_residents` | `id UUID PK`, `invoice_id UUID FK`, `student_id UUID FK`, `room_stay_id UUID FK`, `created_at`; duy nhất `(invoice_id, student_id)` |
| `registration_restrictions` | `id UUID PK`, `student_id UUID FK`, `source_invoice_id UUID FK`, `status VARCHAR(12)` (ACTIVE/RELEASED), `created_at`, `released_at NULL`, `released_by UUID FK NULL`; nguồn/sinh viên đang hoạt động duy nhất |
| `incidents` | `id UUID PK`, `student_id UUID FK`, `description TEXT`, `status VARCHAR(20)`, `closed_at TIMESTAMPTZ NULL`, `created_at`, `updated_at` |
| `incident_events` | `id UUID PK`, `incident_id UUID FK`, `from_status VARCHAR(20)`, `to_status VARCHAR(20)`, `actor_id UUID FK`, `note TEXT NULL`, `created_at` |
| `announcements` | `id UUID PK`, `title VARCHAR(180)`, `body TEXT`, `status VARCHAR(16)`, `author_id UUID FK`, `published_at TIMESTAMPTZ NULL`, dấu thời gian |
| `announcement_reads` | `announcement_id UUID FK`, `student_id UUID FK`, `read_at TIMESTAMPTZ`, khóa chính ghép `(announcement_id, student_id)` |
| `entity_versions` | `id UUID PK`, `entity_type VARCHAR(24)`, `entity_id UUID`, `version_no INTEGER`, `snapshot_schema_version SMALLINT`, `snapshot_json JSONB`, `actor_id UUID FK`, `reason TEXT`, `created_at`; duy nhất `(entity_type, entity_id, version_no)` |
| `audit_events` | `id UUID PK`, `actor_id UUID FK NULL`, `action VARCHAR(48)`, `entity_type VARCHAR(32)`, `record_id UUID`, `previous_version INTEGER NULL`, `new_version INTEGER NULL`, `occurred_at TIMESTAMPTZ`, `reason TEXT`, `change_details JSONB`, `request_id UUID NULL` |

Trạng thái phòng trong DB mô tả tình trạng vận hành; `AVAILABLE`/`FULL` được tính cho API/bảng tổng quan từ lượt ở đang hoạt động và sức chứa. Khu/tầng có thể dùng ACTIVE/INACTIVE. Quản lý có thể đặt MAINTENANCE để loại phòng khỏi phân bổ và mẫu số của tỷ lệ lấp đầy.

## 4. Khóa, ràng buộc, chỉ mục

- Khóa chính UUID; khóa ngoại `ON DELETE RESTRICT` cho quan hệ nghiệp vụ.
- Email chuẩn hóa, student_code, CCCD duy nhất; mã phòng duy nhất trong tầng; mã tầng duy nhất trong khu. Các giá trị duy nhất vẫn được giữ khi xóa mềm.
- Chỉ mục duy nhất từng phần cho một đơn đang hoạt động mỗi sinh viên/đợt (`PENDING`, `UNDER_REVIEW`, `APPROVED`). Đơn bị từ chối/đã hủy cho phép đăng ký lại.
- Chỉ mục duy nhất từng phần cho một yêu cầu chuyển phòng đang chờ mỗi hợp đồng; quyết định chuyển phòng cập nhật yêu cầu và phân phòng trong một giao dịch.
- CHECK sức chứa `IN (4,6,8)`; ngày kết thúc > bắt đầu; tiền `NUMERIC(12,2)` >= 0; hóa đơn đã thanh toán phải có paid_at; hóa đơn chưa thanh toán có paid_at null; chỉ số cuối >= đầu.
- Kiểm tra đối tượng trả hóa đơn: đúng một trong student_id và room_id; tiền điện dùng phòng, tiền thuê/nước/phí khác dùng sinh viên.
- Hóa đơn điện duy nhất theo `(room_id, billing_month, type)`; phiên bản duy nhất theo `(entity_type, entity_id, version_no)`; một lượt ở đang hoạt động/hợp đồng.
- Đánh chỉ mục khóa ngoại và bộ lọc tìm kiếm: mã sinh viên/email, phân cấp/trạng thái phòng, trạng thái/đợt đơn, sinh viên/trạng thái hợp đồng, trạng thái/due_date/kỳ hóa đơn, thực thể/thời gian kiểm toán, thực thể/id/số phiên bản.
- Chỉ dùng JSONB cho bản chụp lịch sử đầy đủ, kèm phiên bản schema; các trường truy vấn/báo cáo thông thường vẫn ở dạng quan hệ. Tránh GIN trừ khi cần truy vấn bản chụp.

## 5. Lưu ý về sức chứa và hóa đơn

Sức chứa phòng bao gồm chỗ đặt đang chờ thanh toán; bất biến về người ở/đặt chỗ phải được bảo vệ trong giao dịch (khóa dòng hoặc đặt chỗ nguyên tử), không dùng cách đếm rồi thêm không nguyên tử. Theo quy tắc nghiệp vụ, chỗ đặt đã duyệt được tính là người ở trong bản chụp điện theo phòng/tháng. Mọi phòng dùng cùng tổng giá phòng mỗi kỳ; số tiền mỗi sinh viên được chia theo sức chứa tối đa.

## 6. Ví dụ rà soát cơ sở dữ liệu

- **Vượt sức chứa:** hai lượt duyệt tranh chỗ cuối; khóa/kiểm tra tuần tự hóa, lượt duyệt thứ hai phải chọn phòng cùng giới đủ điều kiện khác hoặc từ chối.
- **Sửa phiên bản cũ:** hai người quản lý tải phòng phiên bản 3; người đầu commit phiên bản 4; người thứ hai với expected_version 3 nhận 409, không có thay đổi/sự kiện.
- **Xung đột khôi phục:** chặn khôi phục phòng nếu tầng cha đã xóa/không hoạt động hoặc mã duy nhất đã tồn tại.
- **Lịch sử nguyên tử:** lỗi thêm kiểm toán hoàn tác dòng hiện tại và bản chụp phiên bản.
