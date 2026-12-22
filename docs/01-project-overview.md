# 01. Tổng quan dự án

## 1. Tóm tắt

Website quản lý ký túc xá theo Client–Server, hỗ trợ ban quản lý và sinh viên. Đồ án do nhóm hai sinh viên thực hiện, ưu tiên kiến trúc dễ hiểu, dễ triển khai và đủ chặt chẽ để bảo toàn dữ liệu nghiệp vụ.

## 2. Mục tiêu

- Số hóa quản lý tài khoản, hồ sơ sinh viên, khu/tầng/phòng, đăng ký nội trú, hợp đồng, hóa đơn/thanh toán, phản ánh, thông báo và bảng tổng quan.
- Bảo toàn lịch sử thay đổi bằng bản chụp JSONB, kiểm toán chỉ ghi thêm và lịch sử sự kiện.
- Hỗ trợ xóa mềm/khôi phục cho dữ liệu danh mục phù hợp, giao dịch nguyên tử và khóa lạc quan.
- Có tiêu chí nghiệm thu/trường hợp kiểm thử cho từng luồng MVP.

## 3. Người dùng

- **Quản trị viên:** quản lý vai trò, toàn bộ nghiệp vụ, phiên bản và nhật ký kiểm toán.
- **Người quản lý ký túc xá:** vận hành toàn bộ khu ký túc xá, xét duyệt, xếp phòng, lập hóa đơn, ghi nhận thanh toán, xử lý phản ánh và thông báo; không xem nhật ký kiểm toán.
- **Sinh viên:** quản lý một số thông tin liên hệ của mình, đăng ký/chuyển phòng, xem dữ liệu của mình, gửi/đóng phản ánh và xem thông báo.

## 4. Công nghệ

Flask REST API, SQLAlchemy, Alembic, Supabase PostgreSQL, JavaScript/HTML/CSS/Bootstrap tách riêng; Pandas/NumPy/Matplotlib cho báo cáo; Git/GitHub. Không Node.js, Prisma hay ORM ngoài Python.

## 5. Giới hạn phạm vi

Thanh toán thủ công, không cổng thanh toán; không xử lý hồ sơ giấy tờ phức tạp; không trả phòng sớm trực tuyến; không email tự động; không tài khoản nhân viên kỹ thuật; không đặt lại mật khẩu qua email; không bảng tổng quan phân tích nâng cao hay xuất báo cáo Excel/PDF trong MVP.

## 6. Nguyên tắc dữ liệu

Bản ghi hiện tại là trạng thái vận hành hiện tại; bản chụp lưu các phiên bản hồ sơ sinh viên (Student), phòng (Room), đơn đăng ký (Application), hợp đồng (Contract) và hóa đơn (Invoice); kiểm toán/sự kiện ghi ai làm gì, khi nào, vì sao. Xóa mềm không thay thế trạng thái nghiệp vụ. Sự kiện thanh toán và phản ánh được lưu theo cách chỉ ghi thêm.

## 7. Trạng thái thiết kế

Tài liệu này là bản nháp chờ phê duyệt. Chưa tạo mã nguồn, cài phụ thuộc, kết nối cơ sở dữ liệu hay migration. Xem [bản dự thảo thiết kế đầy đủ](superpowers/specs/2026-12-06-dormitory-management-design.md).
