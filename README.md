# Website quản lý và giám sát hoạt động ký túc xá

Đồ án xây dựng hệ thống Client–Server quản lý ký túc xá cho Administrator, Dormitory Manager và Student.

## Trạng thái hiện tại

Task 02 cung cấp Flask app factory, API health/error contract và pytest harness. Domain/schema/migration implementation nằm ở các task sau.

## Stack đã thống nhất

- Backend: Python, Flask REST API, SQLAlchemy, Alembic.
- Frontend: JavaScript, HTML, CSS, Bootstrap (ứng dụng tách riêng gọi REST API).
- Database: Supabase PostgreSQL.
- Data processing/visualization: Pandas, NumPy, Matplotlib.
- Version control: Git và GitHub.
- Không sử dụng Node.js, Prisma hoặc ORM ngoài hệ sinh thái Python.

## Môi trường Python

Dùng Python 3.11 trở lên. Tạo `.venv` ở thư mục gốc để làm môi trường Python chung cho toàn dự án:

```powershell
python -m venv .venv
.venv/Scripts/Activate.ps1
```

Backend có môi trường riêng tại `backend/.venv`; cài dependency backend và test vào môi trường này:

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -e 'backend[test]'
```

## Chạy backend

Chạy server từ thư mục `backend/` bằng Python trong môi trường backend riêng:

```powershell
cd backend
.venv/Scripts/python.exe wsgi.py
```

`backend/.env.example` ghi lại các biến môi trường backend; ứng dụng đọc environment của tiến trình và tự nạp file `.env`. Health smoke chạy được mà không cần file cấu hình hoặc PostgreSQL khả dụng:

Health endpoint: `GET http://127.0.0.1:5000/api/v1/health`. Local development dùng một PostgreSQL DSN local nếu không có `DATABASE_URL`; test config dùng riêng `TEST_DATABASE_URL` hoặc local PostgreSQL DSN mặc định. Test không tự chạy query hay migration trong Task 02.

Chạy tests từ `backend/`:

```powershell
.venv/Scripts/python.exe -m pytest -q
```

Production yêu cầu `SECRET_KEY` và `DATABASE_URL` qua environment. Không commit `.env`, database URL thật, credentials, database dump hoặc dữ liệu cá nhân. Giữ DB URL và secrets trong backend; frontend không kết nối trực tiếp tới PostgreSQL.

## Phạm vi MVP

Authentication và authorization; tài khoản/sinh viên; khu, tầng, phòng; đăng ký, phân phòng, hợp đồng và chuyển phòng; hóa đơn và thanh toán thủ công; sự cố; thông báo; dashboard; versioning, soft delete, restore, audit log, optimistic locking, transaction và tìm kiếm/lọc cơ bản.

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
12. [Full Design Draft](docs/superpowers/specs/2026-12-06-dormitory-management-design.md)

## Quy tắc nghiệp vụ trọng tâm

- Một sinh viên tối đa một đơn nội trú hiệu lực mỗi kỳ; có thể nộp lại sau khi đơn bị từ chối/hủy.
- Khi duyệt, phòng được giữ chỗ và hợp đồng tính từ ngày duyệt; sinh viên phải thanh toán đủ trước khi nhận phòng.
- Tiền phòng và nước thu đầu kỳ; điện lập hóa đơn theo phòng/tháng. Hóa đơn điện nợ quá hạn ảnh hưởng tất cả sinh viên lưu trú trong tháng đó; Dormitory Manager xác nhận gỡ hạn chế sau khi trả.
- Lịch sử phiên bản, audit, soft delete và restore phải tuân thủ cùng transaction và ràng buộc nghiệp vụ.

## Phê duyệt

Thiết kế nền được triển khai theo task breakdown; business schema và migration vẫn cần approval/review theo kế hoạch.
