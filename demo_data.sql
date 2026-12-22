-- Bổ sung dữ liệu giả lập, chỉ dùng cho cơ sở dữ liệu minh họa cục bộ.
-- Hãy nhập dormitory.sql trước. Tập lệnh này không xóa hoặc cập nhật dữ liệu hiện có.
BEGIN;

DO $$
BEGIN
    IF current_database() <> 'dormitory_demo' THEN
        RAISE EXCEPTION 'Chỉ được nhập dữ liệu minh họa vào dormitory_demo';
    END IF;
    IF EXISTS (
        SELECT 1 FROM user_accounts
        WHERE email_normalized ~ '^student[0-9]{3}@example[.]com$'
    ) OR EXISTS (
        SELECT 1 FROM stay_periods WHERE name = 'Kỳ nội trú mẫu'
    ) THEN
        RAISE EXCEPTION 'Dữ liệu minh họa đã tồn tại; không có thay đổi nào được thực hiện';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM user_accounts
        WHERE email_normalized = 'manager@example.com' AND role = 'MANAGER'
          AND status = 'ACTIVE' AND NOT is_deleted
    ) THEN
        RAISE EXCEPTION 'Cần có tài khoản quản lý minh họa đang hoạt động';
    END IF;
    IF (SELECT count(*) FROM rooms WHERE NOT is_deleted AND operational_status = 'ACTIVE') < 50 THEN
        RAISE EXCEPTION 'Cần có ít nhất 50 phòng đang hoạt động';
    END IF;
END $$;

CREATE TEMP TABLE demo_rooms ON COMMIT DROP AS
SELECT id, row_number() OVER (ORDER BY code, id) AS room_number
FROM rooms
WHERE NOT is_deleted AND operational_status = 'ACTIVE'
ORDER BY code, id
LIMIT 50;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM room_stays
        WHERE room_id IN (SELECT id FROM demo_rooms)
          AND status IN ('RESERVED', 'OCCUPIED')
    ) THEN
        RAISE EXCEPTION 'Các phòng minh họa đã được đặt chỗ hoặc có người ở; không có thay đổi nào được thực hiện';
    END IF;
    IF EXISTS (
        SELECT 1 FROM rooms
        WHERE id IN (SELECT id FROM demo_rooms)
          AND (capacity <> 4 OR gender_designation IS NOT NULL)
    ) OR EXISTS (
        SELECT 1 FROM rooms r
        JOIN floors f ON f.id = r.floor_id
        JOIN zones z ON z.id = f.zone_id
        WHERE r.id IN (SELECT id FROM demo_rooms)
          AND (f.is_deleted OR f.status <> 'ACTIVE' OR f.gender_designation IS NOT NULL
               OR z.is_deleted OR z.status <> 'ACTIVE' OR z.gender_designation IS NOT NULL)
    ) THEN
        RAISE EXCEPTION 'Phòng minh họa phải đang hoạt động, không giới hạn giới tính và có sức chứa bốn người';
    END IF;
END $$;

CREATE TEMP TABLE demo_students (
    number integer PRIMARY KEY,
    user_id uuid NOT NULL,
    student_id uuid NOT NULL
) ON COMMIT DROP;

INSERT INTO demo_students
SELECT n, gen_random_uuid(), gen_random_uuid()
FROM generate_series(1, 300) AS n;

INSERT INTO user_accounts (id, email_normalized, password_hash, role, status)
SELECT d.user_id, 'student' || lpad(d.number::text, 3, '0') || '@example.com',
       'scrypt:32768:8:1$fYjbBBIKEUA0mvje$11b62d1e9caff533a4c3c369136711273dafa33be7121b37d34bc8020b7b9088a567099dce367acc1f2b1e69f00ef9040c46168a11ee68f226cef2df656bde4c',
       'STUDENT', 'ACTIVE'
FROM demo_students d;

INSERT INTO students (
    id, user_id, student_code, cccd, full_name, date_of_birth, gender,
    phone_number, address, faculty, class_name, academic_year
)
SELECT d.student_id, d.user_id, 'SVDEMO' || lpad(d.number::text, 3, '0'),
       '100' || lpad(d.number::text, 9, '0'), 'Sinh viên mẫu ' || d.number,
       DATE '2004-01-01' + (d.number % 730),
       CASE WHEN ((d.number - 1) / 4) % 2 = 0 THEN 'MALE' ELSE 'FEMALE' END,
       '09' || lpad(d.number::text, 8, '0'), 'Địa chỉ giả lập ' || d.number,
       (ARRAY['Công nghệ thông tin', 'Kinh tế', 'Ngoại ngữ', 'Kỹ thuật'])[(d.number % 4) + 1],
       'LOP' || lpad(((d.number - 1) / 30 + 1)::text, 2, '0'), '2024-2028'
FROM demo_students d;

CREATE TEMP TABLE demo_period ON COMMIT DROP AS
SELECT gen_random_uuid() AS id, id AS manager_id
FROM user_accounts WHERE email_normalized = 'manager@example.com';

INSERT INTO stay_periods (
    id, name, starts_on, ends_on, status, room_total_price, water_fee_per_student, created_by
)
SELECT id, 'Kỳ nội trú mẫu', current_date - 30, current_date + 150,
       'OPEN', 4000000, 100000, manager_id
FROM demo_period;

INSERT INTO electricity_tariffs (id, stay_period_id, unit_price, effective_month, created_by)
SELECT gen_random_uuid(), id, 3500, date_trunc('month', current_date)::date, manager_id
FROM demo_period;

CREATE TEMP TABLE demo_applications ON COMMIT DROP AS
SELECT d.number, d.student_id, gen_random_uuid() AS id
FROM demo_students d;

INSERT INTO applications (
    id, student_id, stay_period_id, desired_capacity, status, rejection_reason,
    reviewed_by, reviewed_at
)
SELECT a.id, a.student_id, p.id, 4,
       CASE WHEN a.number <= 200 THEN 'APPROVED'
            WHEN a.number <= 260 THEN 'PENDING'
            WHEN a.number <= 280 THEN 'UNDER_REVIEW'
            ELSE 'REJECTED' END,
       CASE WHEN a.number > 280 THEN 'Thông tin cần bổ sung' END,
       CASE WHEN a.number <= 200 OR a.number > 260 THEN p.manager_id END,
       CASE WHEN a.number <= 200 OR a.number > 260 THEN now() END
FROM demo_applications a CROSS JOIN demo_period p;

CREATE TEMP TABLE demo_contracts ON COMMIT DROP AS
SELECT a.number, a.student_id, a.id AS application_id, r.id AS room_id,
       gen_random_uuid() AS id
FROM demo_applications a
JOIN demo_rooms r ON r.room_number = ((a.number - 1) / 4) + 1
WHERE a.number <= 200;

INSERT INTO contracts (
    id, application_id, student_id, stay_period_id, current_room_id,
    status, starts_on, ends_on
)
SELECT c.id, c.application_id, c.student_id, p.id, c.room_id,
       CASE WHEN c.number <= 160 THEN 'ACTIVE' ELSE 'PENDING_PAYMENT' END,
       current_date - 30, current_date + 150
FROM demo_contracts c CROSS JOIN demo_period p;

INSERT INTO room_stays (id, contract_id, room_id, status, starts_on, created_by)
SELECT gen_random_uuid(), c.id, c.room_id,
       CASE WHEN c.number <= 160 THEN 'OCCUPIED' ELSE 'RESERVED' END,
       current_date - 30, p.manager_id
FROM demo_contracts c CROSS JOIN demo_period p;

INSERT INTO invoices (
    id, contract_id, student_id, type, period_start, period_end,
    amount, status, due_at, paid_at
)
SELECT gen_random_uuid(), c.id, c.student_id, charges.type,
       current_date - 30, current_date + 150, charges.amount,
       CASE WHEN c.number <= 160 THEN 'PAID' ELSE 'UNPAID' END,
       now() + interval '14 days',
       CASE WHEN c.number <= 160 THEN now() - interval '10 days' END
FROM demo_contracts c
CROSS JOIN (VALUES ('ROOM_RENT', 1000000), ('WATER', 100000)) AS charges(type, amount);

INSERT INTO payment_events (id, invoice_id, amount, paid_at, recorded_by)
SELECT gen_random_uuid(), i.id, i.amount, i.paid_at, p.manager_id
FROM invoices i
JOIN demo_contracts c ON c.id = i.contract_id
CROSS JOIN demo_period p
WHERE i.status = 'PAID';

INSERT INTO incidents (id, student_id, description, status)
SELECT gen_random_uuid(), student_id, 'Sự cố mẫu ' || number, 'SUBMITTED'
FROM demo_students WHERE number <= 30;

INSERT INTO incident_events (id, incident_id, from_status, to_status, actor_id, note)
SELECT gen_random_uuid(), i.id, NULL, 'SUBMITTED', d.user_id, 'Phản ánh mẫu'
FROM incidents i JOIN demo_students d ON d.student_id = i.student_id;

INSERT INTO announcements (id, title, body, status, author_id, published_at)
SELECT gen_random_uuid(), notice.title, notice.body, 'PUBLISHED', p.manager_id, now()
FROM demo_period p
CROSS JOIN (VALUES
    ('Thông báo nội trú', 'Chào mừng sinh viên đến với kỳ nội trú mẫu.'),
    ('An toàn phòng cháy', 'Vui lòng tuân thủ quy định an toàn phòng cháy.'),
    ('Lịch vệ sinh', 'Vui lòng giữ vệ sinh khu vực chung.')
) AS notice(title, body);

INSERT INTO entity_versions (id, entity_type, entity_id, version_no, snapshot_schema_version, snapshot_json)
SELECT gen_random_uuid(), 'STUDENT', s.id, s.version_id, 1, to_jsonb(s)
FROM students s JOIN demo_students d ON d.student_id = s.id
UNION ALL
SELECT gen_random_uuid(), 'APPLICATION', a.id, a.version_id, 1, to_jsonb(a)
FROM applications a JOIN demo_applications d ON d.id = a.id
UNION ALL
SELECT gen_random_uuid(), 'CONTRACT', c.id, c.version_id, 1, to_jsonb(c)
FROM contracts c JOIN demo_contracts d ON d.id = c.id
UNION ALL
SELECT gen_random_uuid(), 'INVOICE', i.id, i.version_id, 1, to_jsonb(i)
FROM invoices i JOIN demo_contracts d ON d.id = i.contract_id;

COMMIT;
