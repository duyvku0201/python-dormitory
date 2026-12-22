# Website quản lý và giám sát hoạt động ký túc xá

Đồ án xây dựng hệ thống Client–Server quản lý ký túc xá cho Administrator, Dormitory Manager và Student.

## Trạng thái hiện tại

- Backend (Flask REST API + SQLAlchemy + Alembic + PostgreSQL) đã triển khai các module: `health`, `auth`, `periods`, `facilities`, `students`, `applications`, `contracts`, `billing`, `payments`, `incidents`, `announcements`, `history`, `trash` (Tasks 01–15).
- Frontend NiceGUI có các luồng sinh viên, màn hình quản lý nghiệp vụ, dashboard, thùng rác, lịch sử phiên bản và audit; frontend JavaScript/HTML/CSS/Bootstrap cũ vẫn được giữ lại.

## Stack đã thống nhất

- Backend: Python, Flask REST API, SQLAlchemy, Alembic.
- Frontend chính: NiceGUI (Python, gọi REST API); frontend JavaScript/HTML/CSS/Bootstrap cũ vẫn có trong repo.
- Database: PostgreSQL (local hoặc Supabase PostgreSQL).
- Data processing/visualization: Pandas, NumPy, Matplotlib.
- Version control: Git và GitHub.
- Không sử dụng Node.js, Prisma hoặc ORM ngoài hệ sinh thái Python.

## Giao diện NiceGUI

Frontend NiceGUI nằm trong `frontend/nicegui_app.py` và dùng các component Python để dựng
layout, điều hướng, form, bảng dữ liệu và dashboard. NiceGUI gọi API Flask hiện có, không
truy cập database trực tiếp.

Sau khi cài dependency và chạy Flask trên cổng `5000`, khởi động giao diện NiceGUI:

```powershell
.\.venv\Scripts\python.exe frontend\nicegui_app.py
```

Mở `http://127.0.0.1:8080`. Có thể đổi cổng bằng biến `NICEGUI_PORT` và địa chỉ API bằng
`DORMITORY_API_BASE`.

Giao diện có menu theo vai trò, trang tổng quan và các danh sách nội trú; đồng thời hỗ trợ
các luồng đăng ký/hồ sơ sinh viên, CRUD sinh viên và cơ sở vật chất, cấu hình
kỳ nội trú, xét duyệt/xếp phòng, hợp đồng/chuyển phòng/trả phòng, hóa đơn/điện/thanh toán,
sự cố, thông báo, dashboard, thùng rác, lịch sử phiên bản và audit theo quyền. Mọi dữ liệu
vẫn đi qua Flask REST API; NiceGUI không truy cập database trực tiếp. Tài liệu kiến trúc
MVP ban đầu mô tả frontend JavaScript/Bootstrap; giao diện NiceGUI hiện là frontend chính,
còn client cũ vẫn được giữ lại. Phiên NiceGUI được lưu trong bộ nhớ của tiến trình, vì vậy
cần đăng nhập lại sau khi khởi động lại NiceGUI.

## Yêu cầu môi trường

- Python `3.11` trở lên (khuyến nghị kiểm tra bằng `python --version`).
- PostgreSQL `16` (hoặc Supabase PostgreSQL) đang chạy và truy cập được qua cổng `5432`.
- Hai database riêng biệt: `dormitory_dev` (chạy ứng dụng local) và `dormitory_test` (chạy pytest).
- Các lệnh dưới đây viết cho **Windows PowerShell** tại thư mục gốc của repo (`python-dormitory`).

## Hướng dẫn chạy dự án từng bước

### Bước 1: Tạo và kích hoạt môi trường ảo Python (`.venv`)

Tạo `.venv` ở thư mục gốc để dùng chung cho toàn dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell chặn chạy script kích hoạt, cho phép trong phiên hiện tại rồi kích hoạt lại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Bước 2: Cài đặt thư viện backend và test

```powershell
python -m pip install --upgrade pip
python -m pip install -e "backend[test]"
```

Nếu không kích hoạt `.venv`, có thể gọi trực tiếp Python trong `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e "backend[test]"
```

### Bước 3: Tạo file biến môi trường `backend\.env`

Sao chép file mẫu:

```powershell
Copy-Item backend\.env.example backend\.env
```

Mở `backend\.env` và điền thông tin thật của máy bạn (không commit file `.env` lên Git):

```env
APP_ENV=development
SECRET_KEY=replace-with-a-random-local-secret
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/dormitory_dev
TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/dormitory_test
FRONTEND_ORIGIN=http://localhost:8000
```

Tạo nhanh một `SECRET_KEY` ngẫu nhiên bằng Python:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

| Biến | Bắt buộc | Mô tả |
| --- | --- | --- |
| `APP_ENV` | Không (mặc định `development`) | `development`, `testing`, hoặc `production` |
| `SECRET_KEY` | Bắt buộc ở `production` | Khóa ký session/security; dev có thể để ngẫu nhiên cục bộ |
| `DATABASE_URL` | Bắt buộc ở `production` | Chuỗi kết nối PostgreSQL cho app (driver `postgresql+psycopg`) |
| `TEST_DATABASE_URL` | Bắt buộc khi chạy `pytest` | Phải trỏ tới database tên `dormitory_test`; test không bao giờ fallback sang `DATABASE_URL` |
| `FRONTEND_ORIGIN` | Không | Origin frontend được phép gọi API |

### Bước 4: Tạo database PostgreSQL (chỉ làm lần đầu)

Kết nối vào PostgreSQL bằng `psql` (hoặc công cụ như pgAdmin/DBeaver) và tạo 2 database:

```powershell
psql -U postgres -c "CREATE DATABASE dormitory_dev;"
psql -U postgres -c "CREATE DATABASE dormitory_test;"
```

Nếu dùng tài khoản PostgreSQL khác `postgres`, thay `postgres` bằng user của bạn và đảm bảo `DATABASE_URL`, `TEST_DATABASE_URL` trong `backend\.env` khớp với user/password/host/port.

#### Database mẫu để kiểm thử thủ công

Thay vì chạy migration ở Bước 5 trên database mới, có thể nhập file
[dormitory.sql](dormitory.sql), gồm toàn bộ schema hiện tại và dữ liệu mẫu:

```powershell
psql -U postgres -c "CREATE DATABASE dormitory_demo;"
psql -U postgres -d dormitory_demo -v ON_ERROR_STOP=1 -f .\dormitory.sql
```

Chỉ nhập vào **database trống**, không nhập lại vào database đã có schema hoặc dữ liệu.
Đổi tên database trong `DATABASE_URL` của `backend\.env` thành `dormitory_demo`.
File đã ghi nhận migration `0002_contract_transfers`; không cần chạy lại migration
ban đầu, nhưng vẫn chạy `db upgrade` khi dự án có migration mới.

Dữ liệu gồm 3 tòa, mỗi tòa 5 tầng, mỗi tầng 30 phòng (450 phòng, sức chứa mặc định
4 người) và 31 hồ sơ sinh viên để kiểm thử danh sách nhiều trang. Mã phòng có dạng
`<tầng><số phòng 2 chữ số>-<tòa>`; ví dụ `230-2`.
Các tài khoản dùng chung mật khẩu **`Test1234!`**:

| Vai trò | Email |
| --- | --- |
| Administrator | `admin@example.com` |
| Dormitory Manager | `manager@example.com` |
| Student | `student@example.com` |

Ngoài tài khoản mẫu trên, có thêm `student01@example.com` đến
`student30@example.com`, mỗi tài khoản có hồ sơ riêng. Chỉ dùng database và mật khẩu
mẫu trong môi trường kiểm thử cục bộ, không dùng trong production.

### Bước 5: Chạy database migrations

Ứng dụng backend tự nạp `backend\.env` khi khởi động qua `wsgi.py` / `flask --app wsgi`. Chạy lệnh trong thư mục `backend`:

#### Development

```powershell
Push-Location backend
$env:APP_ENV = "development"
python -m flask --app wsgi db upgrade
Pop-Location
```

Quay lui 1 bước migration (nếu cần):

```powershell
Push-Location backend
$env:APP_ENV = "development"
python -m flask --app wsgi db downgrade
Pop-Location
```

#### Testing

> Lưu ý: `pytest` tự tạo một schema tạm và chạy `upgrade` trên `dormitory_test` rồi dọn dẹp sau khi test xong, nên thông thường không cần migrate tay cho test. Nếu vẫn muốn migrate trực tiếp:

```powershell
Push-Location backend
$env:APP_ENV = "testing"
python -m flask --app wsgi db upgrade
Pop-Location
```

#### Production

```powershell
Push-Location backend
$env:APP_ENV = "production"
python -m flask --app wsgi db upgrade
Pop-Location
```

### Bước 6: Khởi động Backend Server

Từ thư mục gốc repo (khi đã kích hoạt `.venv`):

```powershell
python .\backend\wsgi.py
```

Hoặc chạy bằng Flask CLI có auto-reload khi phát triển:

```powershell
Push-Location backend
$env:APP_ENV = "development"
python -m flask --app wsgi run --debug --host 127.0.0.1 --port 5000
Pop-Location
```

Server mặc định lắng nghe tại `http://127.0.0.1:5000`. Mở một terminal khác để kiểm tra server sống:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/v1/health
```

Kết quả mong đợi:

```text
status
------
ok
```

### Bước 7: Chạy bộ kiểm thử (`pytest`)

`backend\tests\conftest.py` tắt việc tự động nạp `backend\.env` trong lúc test để tránh vô tình kết nối sai DB. Vì vậy cần đặt biến `TEST_DATABASE_URL` vào **phiên PowerShell hiện tại** trước khi chạy `pytest`.

Cách 1 — Nạp `TEST_DATABASE_URL` từ `backend\.env` rồi chạy toàn bộ test:

```powershell
$line = Get-Content backend\.env | Where-Object { $_ -match '^TEST_DATABASE_URL=' } | Select-Object -First 1
$env:TEST_DATABASE_URL = ($line -split '=', 2)[1].Trim()
Push-Location backend
..\.venv\Scripts\pytest.exe -v
Pop-Location
```

Cách 2 — Đặt `TEST_DATABASE_URL` trực tiếp (thay `USER:PASSWORD`):

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/dormitory_test"
Push-Location backend
python -m pytest -v
Pop-Location
```

Chạy nhanh 1 file test cụ thể (ví dụ API billing):

```powershell
Push-Location backend
python -m pytest tests/api/test_billing_api.py -v
Pop-Location
```

Chạy ngắn gọn như CI:

```powershell
Push-Location backend
python -m pytest -q
Pop-Location
```

### Chạy frontend shell

Đặt `FRONTEND_ORIGIN=http://127.0.0.1:8000` trong `backend\.env` và khởi động lại backend. Trong terminal khác, chạy từ thư mục gốc:

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory frontend
```

Mở `http://127.0.0.1:8000`. Nếu backend không chạy tại `http://127.0.0.1:5000`, sửa thẻ `api-base` trong `frontend\index.html`. Bootstrap được tải qua CDN; stylesheet nội bộ vẫn cung cấp bố cục cơ bản khi CDN không sẵn có. Không phục vụ thư mục gốc repository qua HTTP.

## Các nhóm API backend đã đăng ký

Tất cả endpoint sử dụng tiền tố `/api/v1`:

- **Health:** `/api/v1/health`
- **Auth:** `/api/v1/auth/...`
- **Periods & Facilities:** `/api/v1/periods...`, `/api/v1/buildings...`, `/api/v1/rooms...`
- **Students, Applications & Contracts:** `/api/v1/students...`, `/api/v1/applications...`, `/api/v1/contracts...`
- **Billing & Electricity:** `/api/v1/invoices`, `/api/v1/invoices/<id>/void`, `/api/v1/invoices/<id>/adjust`, `/api/v1/rooms/<id>/meter-readings`
- **Payments & Restrictions:** `/api/v1/invoices/<id>/record-payment`, `/api/v1/invoices/<id>/release-restrictions`, `/api/v1/restrictions`, `/api/v1/contracts/<id>/financial-adjustments`, `/api/v1/financial-adjustments/<id>/settle`
- **Incidents:** `/api/v1/incidents`, `/api/v1/incidents/<id>`, `/api/v1/incidents/<id>/transition`, `/api/v1/incidents/<id>/close`
- **Announcements:** `/api/v1/announcements`, `/api/v1/announcements/<id>/publish`, `/api/v1/announcements/<id>/archive`, `/api/v1/announcements/<id>/read`
- **History, Audit & Trash:** `/api/v1/history/<entity_type>/<entity_id>/versions`, `/api/v1/history/<entity_type>/<entity_id>/restore`, `/api/v1/audit-events` (Admin), `/api/v1/trash`, `/api/v1/trash/<entity_type>/<record_id>/restore`

Chi tiết request/response xem [docs/08-api-specification.md](docs/08-api-specification.md).

## Lỗi thường gặp

- **`PostgreSQL integration fixtures require TEST_DATABASE_URL`**: bạn chưa set `TEST_DATABASE_URL` trong phiên PowerShell chạy `pytest` (xem lại Bước 7).
- **`TEST_DATABASE_URL must target the PostgreSQL database dormitory_test`**: tên database ở cuối URL phải là `dormitory_test`.
- **Không kết nối được PostgreSQL (`connection refused`)**: kiểm tra dịch vụ PostgreSQL đang chạy trên cổng `5432` (`Get-Service *postgres*`).
- **Lỗi kích hoạt `.venv` trên PowerShell**: chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` rồi kích hoạt lại.

## Tài liệu

Đọc [CONTRIBUTING.md](CONTRIBUTING.md) trước khi thay đổi code. Quy trình nhánh/PR/merge chi tiết ở [docs/git-workflow.md](docs/git-workflow.md).

1. [Project Overview](docs/01-project-overview.md)
2. [Requirements Specification](docs/02-requirements.md)
3. [Use Cases](docs/03-use-cases.md)
4. [System Architecture](docs/04-system-architecture.md)
5. [Database ERD](docs/05-database-erd.md)
6. [Data Versioning Design](docs/06-data-versioning.md)
7. [Soft Delete & Audit Log Design](docs/07-soft-delete-audit-log.md)
8. [REST API Specification](docs/08-api-specification.md)
9. [Development Roadmap](docs/09-development-roadmap.md)
10. [Team Task Allocation](docs/10-team-task-allocation.md)
11. [Database Design Review](docs/11-database-design-review.md)
12. [Implementation Plan](docs/implementation-plan.md)
13. [Task Breakdown](docs/task-breakdown.md)
14. [Full Design Draft](docs/superpowers/specs/2026-12-06-dormitory-management-design.md)

## Quy tắc nghiệp vụ trọng tâm

- Một sinh viên tối đa một đơn nội trú hiệu lực mỗi kỳ; có thể nộp lại sau khi đơn bị từ chối/hủy.
- Khi duyệt, phòng được giữ chỗ và hợp đồng tính từ ngày duyệt; sinh viên phải thanh toán đủ trước khi nhận phòng.
- Tiền phòng và nước thu đầu kỳ; điện lập hóa đơn theo phòng/tháng. Hóa đơn điện nợ quá hạn ảnh hưởng tất cả sinh viên lưu trú trong tháng đó; Dormitory Manager xác nhận gỡ hạn chế sau khi trả.
- Lịch sử phiên bản, audit, soft delete và restore phải tuân thủ cùng transaction và ràng buộc nghiệp vụ.

## Phê duyệt

Thiết kế nền được triển khai theo task breakdown; business schema và migration vẫn cần approval/review theo kế hoạch.
