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
        WHERE email_normalized ~ '^sv[0-9]{3}@vku[.]udn[.]vn$'
    ) OR EXISTS (
        SELECT 1 FROM stay_periods WHERE name = 'HK1 2026-2027 - KTX VKU'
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

CREATE TEMP TABLE demo_catalog (
    stt integer PRIMARY KEY,
    ho text NOT NULL,
    ten_nam text NOT NULL,
    ten_nu text NOT NULL,
    xa_huyen_tinh text NOT NULL
) ON COMMIT DROP;

INSERT INTO demo_catalog (stt, ho, ten_nam, ten_nu, xa_huyen_tinh) VALUES
    (1,  'Nguyễn',  'Minh Quân',   'Thảo Vy',       'Hòa Vang, TP. Đà Nẵng'),
    (2,  'Trần',    'Gia Huy',     'Khánh Linh',    'Duy Xuyên, Quảng Nam'),
    (3,  'Lê',      'Hoàng Nam',   'Ngọc Ánh',      'Lệ Thủy, Quảng Bình'),
    (4,  'Phạm',    'Đức Anh',     'Phương Thảo',   'Điện Bàn, Quảng Nam'),
    (5,  'Hoàng',   'Tuấn Kiệt',   'Bảo Trâm',      'Hương Thủy, TT-Huế'),
    (6,  'Huỳnh',   'Quốc Bảo',    'Thùy Dương',    'Đại Lộc, Quảng Nam'),
    (7,  'Phan',    'Minh Hiếu',   'Mỹ Duyên',      'Bình Sơn, Quảng Ngãi'),
    (8,  'Vũ',      'Thanh Tùng',  'Yến Nhi',       'Gio Linh, Quảng Trị'),
    (9,  'Đặng',    'Nhật Minh',   'Hồng Nhung',    'Thăng Bình, Quảng Nam'),
    (10, 'Bùi',     'Anh Khoa',    'Thanh Thảo',    'Phú Lộc, TT-Huế'),
    (11, 'Đỗ',      'Văn Đức',     'Kim Ngân',      'Tư Nghĩa, Quảng Ngãi'),
    (12, 'Hồ',      'Thành Đạt',   'Mai Phương',    'Quỳnh Lưu, Nghệ An'),
    (13, 'Ngô',     'Khải Nguyên', 'Trúc Linh',     'Núi Thành, Quảng Nam'),
    (14, 'Dương',   'Hữu Phước',   'Bảo Ngọc',      'Cẩm Xuyên, Hà Tĩnh'),
    (15, 'Lý',      'Xuân Trường', 'Tuyết Mai',     'Sơn Tịnh, Quảng Ngãi');

-- Bảng phụ trợ để ghép tên và địa chỉ tự nhiên không trùng lặp nhàm chán cho 300 sinh viên
CREATE TEMP TABLE demo_students (
    number integer PRIMARY KEY,
    user_id uuid NOT NULL,
    student_id uuid NOT NULL
) ON COMMIT DROP;

INSERT INTO demo_students
SELECT n, gen_random_uuid(), gen_random_uuid()
FROM generate_series(1, 300) AS n;

INSERT INTO user_accounts (id, email_normalized, password_hash, role, status)
SELECT d.user_id,
       'sv' || lpad(d.number::text, 3, '0') || '@vku.udn.vn',
       'scrypt:32768:8:1$fYjbBBIKEUA0mvje$11b62d1e9caff533a4c3c369136711273dafa33be7121b37d34bc8020b7b9088a567099dce367acc1f2b1e69f00ef9040c46168a11ee68f226cef2df656bde4c',
       'STUDENT',
       'ACTIVE'
FROM demo_students d;

INSERT INTO students (
    id, user_id, student_code, cccd, full_name, date_of_birth, gender,
    phone_number, address, faculty, class_name, academic_year
)
SELECT d.student_id,
       d.user_id,
       '24IT' || lpad(d.number::text, 3, '0'),
       '048' || lpad((200 + (d.number % 800))::text, 3, '0') || lpad(d.number::text, 6, '0'),
       c_ho.ho || ' ' ||
       CASE WHEN ((d.number - 1) / 4) % 2 = 0 THEN c_ten.ten_nam ELSE c_ten.ten_nu END,
       DATE '2006-01-01' + ((d.number * 37) % 365),
       CASE WHEN ((d.number - 1) / 4) % 2 = 0 THEN 'MALE' ELSE 'FEMALE' END,
       '09' ||
       (ARRAY['05', '35', '82', '79', '41', '68', '32', '89'])[((d.number - 1) % 8) + 1] ||
       lpad(((d.number * 7919) % 1000000)::text, 6, '0'),
       'Thôn ' || (((d.number * 3) % 12) + 1) || ', ' || c_addr.xa_huyen_tinh,
       (ARRAY[
           'Khoa Khoa học Máy tính',
           'Khoa Kỹ thuật Máy tính và Điện tử',
           'Khoa Kinh tế số và Thương mại điện tử',
           'Khoa Ngôn ngữ và Văn hóa quốc tế'
       ])[(d.number % 4) + 1],
       (ARRAY['24GIT', '24NS', '24KT', '24NN'])[((d.number - 1) / 30 + 1)::int % 4 + 1] ||
       lpad((((d.number - 1) / 30)::int % 4 + 1)::text, 2, '0'),
       '2024-2028'
FROM demo_students d
JOIN demo_catalog c_ho   ON c_ho.ho   = (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Huỳnh','Phan','Vũ','Đặng','Bùi','Đỗ','Hồ','Ngô','Dương','Lý'])[((d.number - 1) % 15) + 1]
JOIN demo_catalog c_ten  ON c_ten.ho  = (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Huỳnh','Phan','Vũ','Đặng','Bùi','Đỗ','Hồ','Ngô','Dương','Lý'])[(((d.number - 1) / 2 + (d.number % 3)) % 15) + 1]
JOIN demo_catalog c_addr ON c_addr.ho = (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Huỳnh','Phan','Vũ','Đặng','Bùi','Đỗ','Hồ','Ngô','Dương','Lý'])[(((d.number * 5) % 15) + 1)];

CREATE TEMP TABLE demo_period ON COMMIT DROP AS
SELECT gen_random_uuid() AS id, id AS manager_id
FROM user_accounts WHERE email_normalized = 'manager@example.com';

INSERT INTO stay_periods (
    id, name, starts_on, ends_on, status, room_total_price, water_fee_per_student, created_by
)
SELECT id,
       'HK1 2026-2027 - KTX VKU',
       current_date - 30,
       current_date + 150,
       'OPEN',
       4000000,
       100000,
       manager_id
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
SELECT a.id,
       a.student_id,
       p.id,
       4,
       CASE WHEN a.number <= 200 THEN 'APPROVED'
            WHEN a.number <= 260 THEN 'PENDING'
            WHEN a.number <= 280 THEN 'UNDER_REVIEW'
            ELSE 'REJECTED' END,
       CASE WHEN a.number > 280 THEN
            (ARRAY[
                'Thiếu bản sao CCCD công chứng',
                'Hồ sơ ưu tiên hộ nghèo/cận nghèo chưa cập nhật',
                'Đăng ký trễ hạn xét duyệt đợt 1'
            ])[(a.number % 3) + 1]
       END,
       CASE WHEN a.number <= 200 OR a.number > 260 THEN p.manager_id END,
       CASE WHEN a.number <= 200 OR a.number > 260 THEN now() - interval '7 days' END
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
SELECT c.id,
       c.application_id,
       c.student_id,
       p.id,
       c.room_id,
       CASE WHEN c.number <= 160 THEN 'ACTIVE' ELSE 'PENDING_PAYMENT' END,
       current_date - 30,
       current_date + 150
FROM demo_contracts c CROSS JOIN demo_period p;

INSERT INTO room_stays (id, contract_id, room_id, status, starts_on, created_by)
SELECT gen_random_uuid(),
       c.id,
       c.room_id,
       CASE WHEN c.number <= 160 THEN 'OCCUPIED' ELSE 'RESERVED' END,
       current_date - 30,
       p.manager_id
FROM demo_contracts c CROSS JOIN demo_period p;

INSERT INTO invoices (
    id, contract_id, student_id, type, period_start, period_end,
    amount, status, due_at, paid_at
)
SELECT gen_random_uuid(),
       c.id,
       c.student_id,
       charges.type,
       current_date - 30,
       current_date + 150,
       charges.amount,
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
SELECT gen_random_uuid(),
       student_id,
       (ARRAY[
           'Vòi nước lavabo rò rỉ nhẹ, cần thay gioăng',
           'Bóng đèn tuýp bàn học nhấp nháy khó bật',
           'Điều hòa phòng có tiếng ồn nhỏ khi chạy',
           'Ổ cắm điện gần giường bị lỏng',
           'Quạt trần chạy chậm dù đã bật số lớn',
           'Khóa cửa sổ phòng hơi kẹt khi đóng mở'
       ])[(number % 6) + 1] || ' (Phản ánh #' || number || ')',
       'SUBMITTED'
FROM demo_students
WHERE number <= 30;

INSERT INTO incident_events (id, incident_id, from_status, to_status, actor_id, note)
SELECT gen_random_uuid(),
       i.id,
       NULL,
       'SUBMITTED',
       d.user_id,
       'Sinh viên gửi yêu cầu sửa chữa qua cổng KTX VKU'
FROM incidents i
JOIN demo_students d ON d.student_id = i.student_id;

INSERT INTO announcements (id, title, body, status, author_id, published_at)
SELECT gen_random_uuid(),
       notice.title,
       notice.body,
       'PUBLISHED',
       p.manager_id,
       now()
FROM demo_period p
CROSS JOIN (VALUES
    (
        'Thông báo nhận phòng HK1 2026-2027 - KTX VKU',
        'Sinh viên đã được duyệt hợp đồng vui lòng mang CCCD bản gốc và hoàn tất thanh toán phí nội trú đúng hạn để nhận phòng.'
    ),
    (
        'Quy định PCCC và an toàn thiết bị điện trong phòng ở',
        'Nghiêm cấm tự ý nấu ăn bằng bếp điện công suất lớn, sạc xe điện trong phòng ở và che chắn đầu báo cháy tại hành lang KTX.'
    ),
    (
        'Lịch trực nhật và phân loại rác sinh hoạt hằng tuần',
        'Đề nghị các phòng thu gom rác đúng nơi quy định trước 20h00 mỗi ngày và giữ vệ sinh khu vực sinh hoạt chung, nhà vệ sinh.'
    )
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