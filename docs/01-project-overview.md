# 01. Project Overview

## 1. Tóm tắt

Website quản lý ký túc xá theo Client–Server, hỗ trợ ban quản lý và sinh viên. Đồ án do nhóm hai sinh viên thực hiện, ưu tiên kiến trúc dễ hiểu, dễ triển khai và đủ chặt chẽ để bảo toàn dữ liệu nghiệp vụ.

## 2. Mục tiêu

- Số hóa quản lý tài khoản, hồ sơ sinh viên, khu/tầng/phòng, đăng ký nội trú, hợp đồng, hóa đơn/thanh toán, phản ánh, thông báo và dashboard.
- Bảo toàn lịch sử thay đổi bằng JSONB snapshots, append-only audit và event history.
- Hỗ trợ soft delete/restore cho dữ liệu danh mục phù hợp, transaction nguyên tử và optimistic locking.
- Có tiêu chí nghiệm thu/test case cho từng luồng MVP.

## 3. Người dùng

- **Administrator:** quản lý vai trò, toàn bộ nghiệp vụ, phiên bản và audit log.
- **Dormitory Manager:** vận hành toàn bộ khu ký túc xá, xét duyệt, xếp phòng, lập hóa đơn, ghi nhận thanh toán, xử lý phản ánh và thông báo; không xem audit log.
- **Student:** quản lý một số thông tin liên hệ của mình, đăng ký/chuyển phòng, xem dữ liệu của mình, gửi/đóng phản ánh và xem thông báo.

## 4. Công nghệ

Flask REST API, SQLAlchemy, Alembic, Supabase PostgreSQL, JavaScript/HTML/CSS/Bootstrap tách riêng; Pandas/NumPy/Matplotlib cho báo cáo; Git/GitHub. Không Node.js, Prisma hay ORM ngoài Python.

## 5. Giới hạn phạm vi

Thanh toán thủ công, không cổng thanh toán; không xử lý hồ sơ giấy tờ phức tạp; không trả phòng sớm online; không email tự động; không tài khoản nhân viên kỹ thuật; không reset mật khẩu qua email; không dashboard phân tích nâng cao hay xuất báo cáo Excel/PDF trong MVP.

## 6. Nguyên tắc dữ liệu

Current records là trạng thái vận hành hiện tại; snapshots lưu các phiên bản Student profile, Room, Application, Contract và Invoice; audit/events ghi ai làm gì, khi nào, vì sao. Soft delete không thay thế trạng thái nghiệp vụ. Payment và incident events được lưu append-only.

## 7. Trạng thái thiết kế

Tài liệu này là bản nháp chờ phê duyệt. Chưa tạo source code, cài dependency, kết nối database hay migration. Xem [Full Design Draft](superpowers/specs/2026-12-06-dormitory-management-design.md).
