-- Yêu cầu PostgreSQL 16 trở lên; chỉ nhập vào cơ sở dữ liệu trống.
-- Chỉ dùng cho dữ liệu phát triển/minh họa. Không sử dụng các tài khoản này trong môi trường thực tế.
-- Lược đồ được tạo từ các migration Alembic đến 0002_contract_transfers.
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Đang áp dụng migration  -> 0001_initial_schema

CREATE TABLE user_accounts (
            email_normalized VARCHAR(254) NOT NULL, 
            password_hash TEXT NOT NULL, 
            role VARCHAR(24) NOT NULL, 
            status VARCHAR(16) NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            is_deleted BOOLEAN DEFAULT 'false' NOT NULL, 
            deleted_at TIMESTAMP WITH TIME ZONE, 
            deleted_by UUID, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_user_accounts_role CHECK (role IN ('ADMIN', 'MANAGER', 'STUDENT')), 
            CONSTRAINT ck_user_accounts_status CHECK (status IN ('ACTIVE', 'INACTIVE', 'LOCKED')), 
            CONSTRAINT ck_user_accounts_soft_delete_metadata CHECK ((is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)), 
            UNIQUE (email_normalized), 
            FOREIGN KEY(deleted_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE announcements (
            title VARCHAR(180) NOT NULL, 
            body TEXT NOT NULL, 
            status VARCHAR(16) NOT NULL, 
            author_id UUID NOT NULL, 
            published_at TIMESTAMP WITH TIME ZONE, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_announcements_status CHECK (status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')), 
            FOREIGN KEY(author_id) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE audit_events (
            actor_id UUID, 
            action VARCHAR(48) NOT NULL, 
            entity_type VARCHAR(32) NOT NULL, 
            record_id UUID NOT NULL, 
            previous_version INTEGER, 
            new_version INTEGER, 
            occurred_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            reason TEXT, 
            change_details JSONB DEFAULT '{}' NOT NULL, 
            request_id UUID, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            FOREIGN KEY(actor_id) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE entity_versions (
            entity_type VARCHAR(24) NOT NULL, 
            entity_id UUID NOT NULL, 
            version_no INTEGER NOT NULL, 
            snapshot_schema_version SMALLINT DEFAULT '1' NOT NULL, 
            snapshot_json JSONB NOT NULL, 
            actor_id UUID, 
            reason TEXT, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_entity_versions_entity_version UNIQUE (entity_type, entity_id, version_no), 
            CONSTRAINT ck_entity_versions_entity_type CHECK (entity_type IN ('STUDENT', 'ROOM', 'APPLICATION', 'CONTRACT', 'INVOICE')), 
            CONSTRAINT ck_entity_versions_version_positive CHECK (version_no > 0), 
            CONSTRAINT ck_entity_versions_schema_version_positive CHECK (snapshot_schema_version > 0), 
            FOREIGN KEY(actor_id) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE stay_periods (
            name VARCHAR(100) NOT NULL, 
            starts_on DATE NOT NULL, 
            ends_on DATE NOT NULL, 
            status VARCHAR(16) NOT NULL, 
            room_total_price NUMERIC(12, 2) NOT NULL, 
            water_fee_per_student NUMERIC(12, 2) NOT NULL, 
            created_by UUID NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_stay_periods_date_order CHECK (ends_on > starts_on), 
            CONSTRAINT ck_stay_periods_room_price_nonnegative CHECK (room_total_price >= 0), 
            CONSTRAINT ck_stay_periods_water_fee_nonnegative CHECK (water_fee_per_student >= 0), 
            FOREIGN KEY(created_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE students (
            user_id UUID NOT NULL, 
            student_code VARCHAR(32) NOT NULL, 
            cccd VARCHAR(16) NOT NULL, 
            full_name VARCHAR(160) NOT NULL, 
            date_of_birth DATE NOT NULL, 
            gender VARCHAR(16) NOT NULL, 
            phone_number VARCHAR(24) NOT NULL, 
            address TEXT NOT NULL, 
            faculty VARCHAR(120) NOT NULL, 
            class_name VARCHAR(80) NOT NULL, 
            academic_year VARCHAR(32) NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            is_deleted BOOLEAN DEFAULT 'false' NOT NULL, 
            deleted_at TIMESTAMP WITH TIME ZONE, 
            deleted_by UUID, 
            version_id INTEGER DEFAULT '1' NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_students_user_id UNIQUE (user_id), 
            CONSTRAINT uq_students_student_code UNIQUE (student_code), 
            CONSTRAINT uq_students_cccd UNIQUE (cccd), 
            CONSTRAINT ck_students_soft_delete_metadata CHECK ((is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)), 
            FOREIGN KEY(user_id) REFERENCES user_accounts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(deleted_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE zones (
            code VARCHAR(24) NOT NULL, 
            name VARCHAR(120) NOT NULL, 
            gender_designation VARCHAR(16), 
            status VARCHAR(16) NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            is_deleted BOOLEAN DEFAULT 'false' NOT NULL, 
            deleted_at TIMESTAMP WITH TIME ZONE, 
            deleted_by UUID, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_zones_code UNIQUE (code), 
            CONSTRAINT ck_zones_status CHECK (status IN ('ACTIVE', 'INACTIVE')), 
            CONSTRAINT ck_zones_soft_delete_metadata CHECK ((is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)), 
            FOREIGN KEY(deleted_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE announcement_reads (
            announcement_id UUID NOT NULL, 
            student_id UUID NOT NULL, 
            read_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            PRIMARY KEY (announcement_id, student_id), 
            FOREIGN KEY(announcement_id) REFERENCES announcements (id) ON DELETE RESTRICT, 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT
        );

CREATE TABLE applications (
            student_id UUID NOT NULL, 
            stay_period_id UUID NOT NULL, 
            desired_capacity INTEGER NOT NULL, 
            status VARCHAR(20) NOT NULL, 
            rejection_reason TEXT, 
            submitted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            reviewed_by UUID, 
            reviewed_at TIMESTAMP WITH TIME ZONE, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            version_id INTEGER DEFAULT '1' NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_applications_desired_capacity CHECK (desired_capacity IN (4, 6, 8)), 
            CONSTRAINT ck_applications_status CHECK (status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'REJECTED', 'CANCELLED')), 
            FOREIGN KEY(stay_period_id) REFERENCES stay_periods (id) ON DELETE RESTRICT, 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT, 
            FOREIGN KEY(reviewed_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE electricity_tariffs (
            stay_period_id UUID NOT NULL, 
            unit_price NUMERIC(12, 2) NOT NULL, 
            effective_month DATE NOT NULL, 
            created_by UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_tariffs_period_month UNIQUE (stay_period_id, effective_month), 
            CONSTRAINT ck_tariffs_price_nonnegative CHECK (unit_price >= 0), 
            FOREIGN KEY(stay_period_id) REFERENCES stay_periods (id) ON DELETE RESTRICT, 
            FOREIGN KEY(created_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE floors (
            zone_id UUID NOT NULL, 
            code VARCHAR(24) NOT NULL, 
            name VARCHAR(120) NOT NULL, 
            gender_designation VARCHAR(16), 
            status VARCHAR(16) NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            is_deleted BOOLEAN DEFAULT 'false' NOT NULL, 
            deleted_at TIMESTAMP WITH TIME ZONE, 
            deleted_by UUID, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_floors_zone_code UNIQUE (zone_id, code), 
            CONSTRAINT ck_floors_status CHECK (status IN ('ACTIVE', 'INACTIVE')), 
            FOREIGN KEY(zone_id) REFERENCES zones (id) ON DELETE RESTRICT, 
            CONSTRAINT ck_floors_soft_delete_metadata CHECK ((is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)), 
            FOREIGN KEY(deleted_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE incidents (
            student_id UUID NOT NULL, 
            description TEXT NOT NULL, 
            status VARCHAR(20) NOT NULL, 
            closed_at TIMESTAMP WITH TIME ZONE, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_incidents_status CHECK (status IN ('SUBMITTED', 'RECEIVED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')), 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT
        );

CREATE TABLE incident_events (
            incident_id UUID NOT NULL, 
            from_status VARCHAR(20), 
            to_status VARCHAR(20) NOT NULL, 
            actor_id UUID NOT NULL, 
            note TEXT, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE RESTRICT, 
            FOREIGN KEY(actor_id) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE rooms (
            floor_id UUID NOT NULL, 
            code VARCHAR(24) NOT NULL, 
            capacity INTEGER NOT NULL, 
            gender_designation VARCHAR(16), 
            operational_status VARCHAR(16) NOT NULL, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            is_deleted BOOLEAN DEFAULT 'false' NOT NULL, 
            deleted_at TIMESTAMP WITH TIME ZONE, 
            deleted_by UUID, 
            version_id INTEGER DEFAULT '1' NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_rooms_floor_code UNIQUE (floor_id, code), 
            CONSTRAINT ck_rooms_capacity CHECK (capacity IN (4, 6, 8)), 
            CONSTRAINT ck_rooms_operational_status CHECK (operational_status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')), 
            FOREIGN KEY(floor_id) REFERENCES floors (id) ON DELETE RESTRICT, 
            CONSTRAINT ck_rooms_soft_delete_metadata CHECK ((is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)), 
            FOREIGN KEY(deleted_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE contracts (
            application_id UUID NOT NULL, 
            student_id UUID NOT NULL, 
            stay_period_id UUID NOT NULL, 
            current_room_id UUID NOT NULL, 
            status VARCHAR(24) NOT NULL, 
            starts_on DATE NOT NULL, 
            ends_on DATE NOT NULL, 
            end_reason TEXT, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            version_id INTEGER DEFAULT '1' NOT NULL, 
            PRIMARY KEY (id), 
            FOREIGN KEY(application_id) REFERENCES applications (id) ON DELETE RESTRICT, 
            FOREIGN KEY(stay_period_id) REFERENCES stay_periods (id) ON DELETE RESTRICT, 
            FOREIGN KEY(current_room_id) REFERENCES rooms (id) ON DELETE RESTRICT, 
            CONSTRAINT ck_contracts_date_order CHECK (ends_on > starts_on), 
            UNIQUE (application_id), 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT
        );

CREATE TABLE invoices (
            contract_id UUID, 
            student_id UUID, 
            room_id UUID, 
            type VARCHAR(20) NOT NULL, 
            period_start DATE NOT NULL, 
            period_end DATE NOT NULL, 
            billing_month DATE, 
            amount NUMERIC(12, 2) NOT NULL, 
            status VARCHAR(12) NOT NULL, 
            due_at TIMESTAMP WITH TIME ZONE NOT NULL, 
            paid_at TIMESTAMP WITH TIME ZONE, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            version_id INTEGER DEFAULT '1' NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_invoices_single_owner CHECK ((student_id IS NOT NULL) <> (room_id IS NOT NULL)), 
            CONSTRAINT ck_invoices_electricity_room_owner CHECK ((type = 'ELECTRICITY' AND room_id IS NOT NULL) OR (type <> 'ELECTRICITY' AND student_id IS NOT NULL)), 
            CONSTRAINT ck_invoices_amount_nonnegative CHECK (amount >= 0), 
            CONSTRAINT ck_invoices_paid_at_matches_status CHECK ((status = 'PAID' AND paid_at IS NOT NULL) OR (status <> 'PAID' AND paid_at IS NULL)), 
            CONSTRAINT ck_invoices_period_order CHECK (period_end >= period_start), 
            CONSTRAINT uq_invoices_room_month_type UNIQUE (room_id, billing_month, type), 
            FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT, 
            FOREIGN KEY(room_id) REFERENCES rooms (id) ON DELETE RESTRICT
        );

CREATE TABLE room_stays (
            contract_id UUID NOT NULL, 
            room_id UUID NOT NULL, 
            status VARCHAR(16) NOT NULL, 
            starts_on DATE NOT NULL, 
            ends_on DATE, 
            created_by UUID NOT NULL, 
            ended_by UUID, 
            id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_room_stays_date_order CHECK (ends_on IS NULL OR ends_on > starts_on), 
            CONSTRAINT ck_room_stays_status CHECK (status IN ('RESERVED', 'OCCUPIED', 'ENDED')), 
            FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(room_id) REFERENCES rooms (id) ON DELETE RESTRICT, 
            FOREIGN KEY(created_by) REFERENCES user_accounts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(ended_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE bill_residents (
            invoice_id UUID NOT NULL, 
            student_id UUID NOT NULL, 
            room_stay_id UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_bill_residents_invoice_student UNIQUE (invoice_id, student_id), 
            FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT, 
            FOREIGN KEY(room_stay_id) REFERENCES room_stays (id) ON DELETE RESTRICT, 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT
        );

CREATE TABLE financial_adjustments (
            invoice_id UUID, 
            contract_id UUID NOT NULL, 
            kind VARCHAR(12) NOT NULL, 
            amount NUMERIC(12, 2) NOT NULL, 
            reason TEXT NOT NULL, 
            status VARCHAR(12) NOT NULL, 
            created_by UUID NOT NULL, 
            settled_at TIMESTAMP WITH TIME ZONE, 
            settled_by UUID, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_financial_adjustments_kind CHECK (kind IN ('CHARGE', 'REFUND')), 
            CONSTRAINT ck_financial_adjustments_amount_positive CHECK (amount > 0), 
            CONSTRAINT ck_financial_adjustments_status CHECK (status IN ('PENDING', 'SETTLED')), 
            FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT, 
            FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(created_by) REFERENCES user_accounts (id) ON DELETE RESTRICT, 
            FOREIGN KEY(settled_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE meter_readings (
            room_id UUID NOT NULL, 
            invoice_id UUID NOT NULL, 
            billing_month DATE NOT NULL, 
            start_kwh BIGINT NOT NULL, 
            end_kwh BIGINT NOT NULL, 
            unit_price NUMERIC(12, 2) NOT NULL, 
            recorded_by UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_meter_readings_room_month UNIQUE (room_id, billing_month), 
            CONSTRAINT uq_meter_readings_invoice UNIQUE (invoice_id), 
            CONSTRAINT ck_meter_readings_start_nonnegative CHECK (start_kwh >= 0), 
            CONSTRAINT ck_meter_readings_end_after_start CHECK (end_kwh >= start_kwh), 
            CONSTRAINT ck_meter_readings_price_nonnegative CHECK (unit_price >= 0), 
            FOREIGN KEY(room_id) REFERENCES rooms (id) ON DELETE RESTRICT, 
            FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT, 
            FOREIGN KEY(recorded_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE payment_events (
            invoice_id UUID NOT NULL, 
            amount NUMERIC(12, 2) NOT NULL, 
            paid_at TIMESTAMP WITH TIME ZONE NOT NULL, 
            recorded_by UUID NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT uq_payment_events_invoice UNIQUE (invoice_id), 
            CONSTRAINT ck_payment_events_amount_positive CHECK (amount > 0), 
            FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT, 
            FOREIGN KEY(recorded_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE TABLE registration_restrictions (
            student_id UUID NOT NULL, 
            source_invoice_id UUID NOT NULL, 
            status VARCHAR(12) NOT NULL, 
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
            released_at TIMESTAMP WITH TIME ZONE, 
            released_by UUID, 
            id UUID NOT NULL, 
            PRIMARY KEY (id), 
            CONSTRAINT ck_registration_restrictions_status CHECK (status IN ('ACTIVE', 'RELEASED')), 
            FOREIGN KEY(source_invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT, 
            FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE RESTRICT, 
            FOREIGN KEY(released_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
        );

CREATE INDEX ix_announcement_reads_student ON announcement_reads (student_id);

CREATE INDEX ix_applications_period_status ON applications (stay_period_id, status);

CREATE INDEX ix_audit_events_actor_time ON audit_events (actor_id, occurred_at);

CREATE INDEX ix_audit_events_entity_time ON audit_events (entity_type, record_id, occurred_at);

CREATE INDEX ix_bill_residents_student ON bill_residents (student_id);

CREATE INDEX ix_contracts_current_room ON contracts (current_room_id);

CREATE INDEX ix_contracts_student_status ON contracts (student_id, status);

CREATE INDEX ix_entity_versions_entity_id_version ON entity_versions (entity_type, entity_id, version_no);

CREATE INDEX ix_financial_adjustments_contract ON financial_adjustments (contract_id);

CREATE INDEX ix_financial_adjustments_invoice ON financial_adjustments (invoice_id);

CREATE INDEX ix_floors_status ON floors (status);

CREATE INDEX ix_incident_events_incident ON incident_events (incident_id);

CREATE INDEX ix_incidents_status_created_at ON incidents (status, created_at);

CREATE INDEX ix_invoices_due_at ON invoices (due_at);

CREATE INDEX ix_invoices_period_start ON invoices (period_start);

CREATE INDEX ix_invoices_room_status ON invoices (room_id, status);

CREATE INDEX ix_invoices_status_due_at ON invoices (status, due_at);

CREATE INDEX ix_invoices_student_status ON invoices (student_id, status);

CREATE INDEX ix_room_stays_room ON room_stays (room_id);

CREATE INDEX ix_rooms_floor_operational_status ON rooms (floor_id, operational_status);

CREATE INDEX ix_rooms_operational_status ON rooms (operational_status);

CREATE INDEX ix_zones_status ON zones (status);

CREATE UNIQUE INDEX uq_applications_active_student_period ON applications (student_id, stay_period_id) WHERE status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED');

CREATE UNIQUE INDEX uq_registration_restrictions_active_source_student ON registration_restrictions (student_id, source_invoice_id) WHERE status = 'ACTIVE';

CREATE UNIQUE INDEX uq_room_stays_active_contract ON room_stays (contract_id) WHERE status IN ('RESERVED', 'OCCUPIED');

INSERT INTO alembic_version (version_num) VALUES ('0001_initial_schema') RETURNING alembic_version.version_num;

-- Đang áp dụng migration 0001_initial_schema -> 0002_contract_transfers

CREATE TABLE contract_transfers (
    contract_id UUID NOT NULL, 
    from_room_id UUID NOT NULL, 
    to_room_id UUID NOT NULL, 
    requested_by UUID NOT NULL, 
    status VARCHAR(12) NOT NULL, 
    reason TEXT NOT NULL, 
    decision_reason TEXT, 
    decided_by UUID, 
    decided_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_contract_transfers_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')), 
    CONSTRAINT ck_contract_transfers_reason CHECK (length(trim(reason)) > 0), 
    FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE RESTRICT, 
    FOREIGN KEY(from_room_id) REFERENCES rooms (id) ON DELETE RESTRICT, 
    FOREIGN KEY(to_room_id) REFERENCES rooms (id) ON DELETE RESTRICT, 
    FOREIGN KEY(requested_by) REFERENCES user_accounts (id) ON DELETE RESTRICT, 
    FOREIGN KEY(decided_by) REFERENCES user_accounts (id) ON DELETE RESTRICT
);

CREATE INDEX ix_contract_transfers_status_created_at ON contract_transfers (status, created_at);

CREATE UNIQUE INDEX uq_contract_transfers_pending_contract ON contract_transfers (contract_id) WHERE status = 'PENDING';

UPDATE alembic_version SET version_num='0002_contract_transfers' WHERE alembic_version.version_num = '0001_initial_schema';

-- Mật khẩu mẫu cho các tài khoản phát triển/minh họa: Test1234!
INSERT INTO user_accounts (id, email_normalized, password_hash, role, status)
SELECT gen_random_uuid(), email, 
       'scrypt:32768:8:1$fYjbBBIKEUA0mvje$11b62d1e9caff533a4c3c369136711273dafa33be7121b37d34bc8020b7b9088a567099dce367acc1f2b1e69f00ef9040c46168a11ee68f226cef2df656bde4c',
       role, 'ACTIVE'
FROM (VALUES
    ('admin@example.com', 'ADMIN'),
    ('manager@example.com', 'MANAGER'),
    ('student@example.com', 'STUDENT'),
    ('sv.vku.sample@vku.udn.vn', 'STUDENT')
) AS sample_accounts(email, role);

INSERT INTO students (
    id, user_id, student_code, cccd, full_name, date_of_birth, gender,
    phone_number, address, faculty, class_name, academic_year
)
SELECT gen_random_uuid(), id, '24IT000', '048206000101', 'Trần Quốc Bảo',
       DATE '2006-03-15', 'MALE', '0905123400', 'Thôn 2, Hòa Vang, TP. Đà Nẵng',
       'Khoa Khoa học Máy tính', '24GIT01', '2024-2028'
FROM user_accounts
WHERE email_normalized = 'sv.vku.sample@vku.udn.vn';

INSERT INTO students (
    id, user_id, student_code, cccd, full_name, date_of_birth, gender,
    phone_number, address, faculty, class_name, academic_year
)
SELECT gen_random_uuid(), id, '24NS000', '048206000102', 'Nguyễn Thảo Vy',
       DATE '2006-08-22', 'FEMALE', '0935123401', 'Xã Điện Nam Bắc, Điện Bàn, Quảng Nam',
       'Khoa Kinh tế số và Thương mại điện tử', '24NS01', '2024-2028'
FROM user_accounts
WHERE email_normalized = 'student@example.com';

INSERT INTO zones (id, code, name, status)
SELECT gen_random_uuid(), z.code, z.name, 'ACTIVE'
FROM (VALUES
    ('KHU_A', 'Khu A - KTX VKU (Hòa Quý)'),
    ('KHU_B', 'Khu B - KTX VKU'),
    ('KHU_C', 'Khu C - KTX VKU')
) AS z(code, name);

INSERT INTO floors (id, zone_id, code, name, status)
SELECT gen_random_uuid(), z.id, floor_number::text, 'Tầng ' || floor_number, 'ACTIVE'
FROM zones AS z
CROSS JOIN generate_series(1, 5) AS floor_number;

INSERT INTO rooms (id, floor_id, code, capacity, operational_status)
SELECT gen_random_uuid(), f.id,
       z.code || '-T' || f.code || '-P' || lpad(room_number::text, 2, '0'),
       4, 'ACTIVE'
FROM floors AS f
JOIN zones AS z ON z.id = f.zone_id
CROSS JOIN generate_series(1, 30) AS room_number;

-- Giữ lại ảnh chụp ban đầu cần thiết cho các thực thể được quản lý phiên bản.
INSERT INTO entity_versions (
    id, entity_type, entity_id, version_no, snapshot_schema_version, snapshot_json
)
SELECT gen_random_uuid(), 'ROOM', id, version_id, 1, to_jsonb(rooms)
FROM rooms;

INSERT INTO entity_versions (
    id, entity_type, entity_id, version_no, snapshot_schema_version, snapshot_json
)
SELECT gen_random_uuid(), 'STUDENT', id, version_id, 1, to_jsonb(students)
FROM students;

COMMIT;