# 05. Database ERD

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

## 2. Tables

| Table | Main columns / purpose | History |
|---|---|---|
| `user_accounts` | id, email, password_hash, role, status | soft delete + audit |
| `students` | user_id, student_code, CCCD, name, DOB, gender, phone, address, faculty, class, academic_year | JSONB snapshots + soft delete |
| `zones` | code, name, gender assignment, status | audit; soft delete under constraints |
| `floors` | zone_id, code, gender assignment, status | audit; soft delete under constraints |
| `rooms` | floor_id, code, capacity 4/6/8, gender assignment, status | snapshots + soft delete under constraints |
| `stay_periods` | start/end, status, common room tariff, water tariff, electric tariff/effective dates | audit only |
| `applications` | student, period, desired capacity, status, reject reason | snapshots; retained, not deleted |
| `contracts` | student, application, status, start/end, current terms | snapshots; retained, not deleted |
| `contract_transfers` | contract, source/target room, request and decision status/reason | retained request history; one pending request per contract |
| `room_stays` | contract, room, start/end, RESERVED/OCCUPIED/ENDED | interval history + audit |
| `invoices` | student xor room, contract, type, month/period, amount, due_date, status, paid_at | snapshots; void/adjust |
| `meter_readings` | room/month, start/end kWh, tariff snapshot | append-only per period |
| `payment_events` | invoice, amount, paid_at, recorded_by Manager | append-only; no payment method |
| `financial_adjustments` | invoice/contract, charge-or-refund, amount, reason, settlement status/date | append-only adjustment ledger |
| `bill_residents` | invoice, student, room-stay overlap | occupancy snapshot; no personal debt |
| `registration_restrictions` | student, source invoice, ACTIVE/RELEASED, confirmation actor/time | event/audit history |
| `incidents` | student, description, current status | event history; status, no trash |
| `incident_events` | incident, from/to status, actor, time, comment | append-only |
| `announcements` | author, message, DRAFT/PUBLISHED/ARCHIVED | audit only |
| `announcement_reads` | announcement, student, read_at | retained |
| `entity_versions` | entity type/id, version number, JSONB snapshot, actor, reason, created_at | append-only; 5 entities only |
| `audit_events` | actor, action, entity/table/id, prev/new version, timestamp, reason, details | append-only |

## 3. PostgreSQL column outline

All primary keys use `UUID`. All timestamps use `TIMESTAMPTZ`; period and billing boundaries use `DATE`. Currency uses `NUMERIC(12,2)`. Names below are logical schema names, not source code.

| Table | Core columns and types |
|---|---|
| `user_accounts` | `id UUID PK`, `email_normalized VARCHAR(254) UNIQUE`, `password_hash TEXT`, `role VARCHAR(24) CHECK`, `status VARCHAR(16)`, `is_deleted BOOLEAN`, `deleted_at TIMESTAMPTZ`, `deleted_by UUID FK`, `created_at`, `updated_at` |
| `students` | `id UUID PK`, `user_id UUID UNIQUE FK`, `student_code VARCHAR(32) UNIQUE`, `cccd VARCHAR(16) UNIQUE`, `full_name VARCHAR(160)`, `date_of_birth DATE`, `gender VARCHAR(16)`, `phone_number VARCHAR(24)`, `address TEXT`, `faculty VARCHAR(120)`, `class_name VARCHAR(80)`, `academic_year VARCHAR(32)`, `version_id INTEGER`, soft-delete metadata and timestamps |
| `zones` | `id UUID PK`, `code VARCHAR(24) UNIQUE`, `name VARCHAR(120)`, `gender_designation VARCHAR(16) NULL`, `status VARCHAR(16)`, soft-delete metadata, timestamps |
| `floors` | `id UUID PK`, `zone_id UUID FK`, `code VARCHAR(24)`, `name VARCHAR(120)`, `gender_designation VARCHAR(16) NULL`, `status VARCHAR(16)`, soft-delete metadata, timestamps; unique `(zone_id, code)` |
| `rooms` | `id UUID PK`, `floor_id UUID FK`, `code VARCHAR(24)`, `capacity SMALLINT CHECK (4,6,8)`, `gender_designation VARCHAR(16) NULL`, `operational_status VARCHAR(16)` (ACTIVE/MAINTENANCE/INACTIVE), `version_id INTEGER`, soft-delete metadata, timestamps; unique `(floor_id, code)` |
| `stay_periods` | `id UUID PK`, `name VARCHAR(100)`, `starts_on DATE`, `ends_on DATE`, `status VARCHAR(16)`, `room_total_price NUMERIC(12,2)`, `water_fee_per_student NUMERIC(12,2)`, `created_by UUID FK`, timestamps |
| `electricity_tariffs` | `id UUID PK`, `stay_period_id UUID FK`, `unit_price NUMERIC(12,2)`, `effective_month DATE`, `created_by UUID FK`, `created_at`; unique `(stay_period_id, effective_month)` |
| `applications` | `id UUID PK`, `student_id UUID FK`, `stay_period_id UUID FK`, `desired_capacity SMALLINT`, `status VARCHAR(20)`, `rejection_reason TEXT NULL`, `submitted_at`, `reviewed_by UUID FK NULL`, `reviewed_at NULL`, `version_id INTEGER`, timestamps |
| `contracts` | `id UUID PK`, `application_id UUID UNIQUE FK`, `student_id UUID FK`, `stay_period_id UUID FK`, `current_room_id UUID FK`, `status VARCHAR(24)`, `starts_on DATE` (=approval date), `ends_on DATE`, `end_reason TEXT NULL`, `version_id INTEGER`, timestamps |
| `contract_transfers` | `id UUID PK`, `contract_id UUID FK`, `from_room_id UUID FK`, `to_room_id UUID FK`, `requested_by UUID FK`, `status VARCHAR(12)` (PENDING/APPROVED/REJECTED), `reason TEXT`, `decision_reason TEXT NULL`, `decided_by UUID FK NULL`, `decided_at TIMESTAMPTZ NULL`, timestamps; one PENDING request per contract |
| `room_stays` | `id UUID PK`, `contract_id UUID FK`, `room_id UUID FK`, `status VARCHAR(16)` (RESERVED/OCCUPIED/ENDED), `starts_on DATE`, `ends_on DATE NULL`, `created_by UUID FK`, `ended_by UUID FK NULL`, timestamps; one non-ended stay/contract |
| `invoices` | `id UUID PK`, `contract_id UUID FK NULL`, `student_id UUID FK NULL`, `room_id UUID FK NULL`, `type VARCHAR(20)`, `period_start DATE`, `period_end DATE`, `billing_month DATE NULL`, `amount NUMERIC(12,2)`, `status VARCHAR(12)` (UNPAID/PAID/VOID), `due_at TIMESTAMPTZ`, `paid_at TIMESTAMPTZ NULL`, `version_id INTEGER`, timestamps |
| `meter_readings` | `id UUID PK`, `room_id UUID FK`, `invoice_id UUID UNIQUE FK`, `billing_month DATE`, `start_kwh BIGINT`, `end_kwh BIGINT`, `unit_price NUMERIC(12,2)`, `recorded_by UUID FK`, `created_at`; unique `(room_id, billing_month)` |
| `payment_events` | `id UUID PK`, `invoice_id UUID UNIQUE FK`, `amount NUMERIC(12,2)`, `paid_at TIMESTAMPTZ`, `recorded_by UUID FK` (Manager), `created_at` |
| `financial_adjustments` | `id UUID PK`, `invoice_id UUID FK NULL`, `contract_id UUID FK`, `kind VARCHAR(12)` (CHARGE/REFUND), `amount NUMERIC(12,2)`, `reason TEXT`, `status VARCHAR(12)` (PENDING/SETTLED), `created_by UUID FK`, `settled_at TIMESTAMPTZ NULL`, `settled_by UUID FK NULL`, `created_at` |
| `bill_residents` | `id UUID PK`, `invoice_id UUID FK`, `student_id UUID FK`, `room_stay_id UUID FK`, `created_at`; unique `(invoice_id, student_id)` |
| `registration_restrictions` | `id UUID PK`, `student_id UUID FK`, `source_invoice_id UUID FK`, `status VARCHAR(12)` (ACTIVE/RELEASED), `created_at`, `released_at NULL`, `released_by UUID FK NULL`; unique active source/student |
| `incidents` | `id UUID PK`, `student_id UUID FK`, `description TEXT`, `status VARCHAR(20)`, `closed_at TIMESTAMPTZ NULL`, `created_at`, `updated_at` |
| `incident_events` | `id UUID PK`, `incident_id UUID FK`, `from_status VARCHAR(20)`, `to_status VARCHAR(20)`, `actor_id UUID FK`, `note TEXT NULL`, `created_at` |
| `announcements` | `id UUID PK`, `title VARCHAR(180)`, `body TEXT`, `status VARCHAR(16)`, `author_id UUID FK`, `published_at TIMESTAMPTZ NULL`, timestamps |
| `announcement_reads` | `announcement_id UUID FK`, `student_id UUID FK`, `read_at TIMESTAMPTZ`, composite PK `(announcement_id, student_id)` |
| `entity_versions` | `id UUID PK`, `entity_type VARCHAR(24)`, `entity_id UUID`, `version_no INTEGER`, `snapshot_schema_version SMALLINT`, `snapshot_json JSONB`, `actor_id UUID FK`, `reason TEXT`, `created_at`; unique `(entity_type, entity_id, version_no)` |
| `audit_events` | `id UUID PK`, `actor_id UUID FK NULL`, `action VARCHAR(48)`, `entity_type VARCHAR(32)`, `record_id UUID`, `previous_version INTEGER NULL`, `new_version INTEGER NULL`, `occurred_at TIMESTAMPTZ`, `reason TEXT`, `change_details JSONB`, `request_id UUID NULL` |

Room DB status describes operational state; `AVAILABLE`/`FULL` is calculated for API/dashboard from active room stays and capacity. Zones/floors can use ACTIVE/INACTIVE. A manager may set MAINTENANCE, which excludes room from allocation and fill-rate denominator.

## 4. Keys, constraints, indexes

- UUID primary keys; FK `ON DELETE RESTRICT` for business relationships.
- Unique normalized email, student_code, CCCD; room code unique within floor; floor code within zone. Unique constraints remain occupied when soft deleted.
- Partial unique index for one active application per student/period (`PENDING`, `UNDER_REVIEW`, `APPROVED`). Rejected/cancelled permits reapply.
- Partial unique index for one pending transfer request per contract; transfer decisions update the request and assignment in one transaction.
- Capacity CHECK `IN (4,6,8)`; end date > start; money `NUMERIC(12,2)` >= 0; paid invoice must have paid_at; unpaid invoice has null paid_at; meter end >= start.
- Invoice payer check: exactly one of student_id and room_id; electricity uses room, rent/water/other fees use student.
- Unique electricity invoice `(room_id, billing_month, type)`; unique version `(entity_type, entity_id, version_no)`; one active room stay/contract.
- Index foreign keys and search filters: student code/email, room hierarchy/status, application status/period, contract student/status, invoice status/due_date/period, audit entity/time, version entity/id/number.
- Use JSONB for historical full snapshots only, with schema version; normal query/report fields remain relational. Avoid GIN unless snapshot querying becomes necessary.

## 5. Capacity and billing notes

Room capacity includes pending-payment reservations; room occupancy/reservation invariant must be guarded within transaction (row lock or atomic capacity reservation), not by non-atomic count-then-insert. Approved reservations count as residents in room/month electricity snapshots, per business rule. All rooms use the same total room price per period; per-student amount divides by maximum capacity.

## 6. Database review examples

- **Overbooking:** two approvals compete for the last slot; lock/check serializes, second approval must pick another eligible same-gender room or reject.
- **Stale edit:** two Managers load room version 3; first commits version 4; second with expected_version 3 receives 409, no change/event.
- **Restore conflict:** restoring a room is blocked if its parent floor is deleted/inactive or its unique code is already present.
- **Atomic history:** failed audit insert rolls back current row and version snapshot.
