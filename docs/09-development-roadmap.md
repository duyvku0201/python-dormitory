# 09. Lộ trình phát triển

## Giai đoạn 1 — Phân tích và thiết kế hệ thống

Phê duyệt yêu cầu/thiết kế, ERD, máy trạng thái, hợp đồng API, chính sách phiên bản/xóa mềm/kiểm toán và tiêu chí nghiệm thu. Giải quyết các quyết định thiết kế trong bản dự thảo đầy đủ.

**Điều kiện hoàn thành:** người dùng phê duyệt toàn bộ thiết kế; cả hai thành viên hiểu ranh giới module.

## Giai đoạn 2 — Khởi tạo dự án

Tạo kho GitHub, cấu trúc ứng dụng Python Flask, xử lý cấu hình/bí mật, model SQLAlchemy, migration Alembic ban đầu, dự án phát triển Supabase, dữ liệu seed tổng hợp, khung frontend và API client.

**Điều kiện hoàn thành:** có hướng dẫn khởi động cục bộ rõ ràng và migration đầu tiên đã được rà soát.

## Giai đoạn 3 — Phát triển backend

Xác thực/RBAC; CRUD sinh viên/cơ sở vật chất; đơn/duyệt/đặt phòng; hợp đồng/chuyển phòng/trả phòng; hóa đơn/chỉ số điện/thanh toán/hạn chế; phiên bản/kiểm toán/xóa mềm/khôi phục; endpoint phản ánh, thông báo và bảng tổng quan.

**Điều kiện hoàn thành:** kiểm thử endpoint bao phủ chuyển trạng thái nghiệp vụ và các bất biến giao dịch.

## Giai đoạn 4 — Phát triển frontend

Giao diện JavaScript/Bootstrap riêng: đăng nhập/hồ sơ, quản lý sinh viên/cơ sở vật chất, xét duyệt đơn/phân phòng, hợp đồng/chuyển phòng, hóa đơn/thanh toán, phản ánh, thông báo, bảng tổng quan, thùng rác/lịch sử.

**Điều kiện hoàn thành:** UI theo vai trò hoạt động với API; server vẫn là nơi quyết định quyền cuối cùng.

## Giai đoạn 5 — Xử lý và trực quan hóa dữ liệu

Định nghĩa các số liệu tổng hợp trên bảng tổng quan; dùng Pandas/NumPy để tổng hợp theo nhóm khi hữu ích; biểu đồ Matplotlib cho tỷ lệ lấp đầy, doanh thu/trạng thái thanh toán. Xác minh công thức bằng dữ liệu tổng hợp.

**Điều kiện hoàn thành:** mọi chỉ số chính khớp với dữ liệu kiểm thử đã biết.

## Giai đoạn 6 — Kiểm thử và bảo đảm chất lượng

Kiểm thử đơn vị/service/API/DB; kiểm thử ràng buộc, hoàn tác giao dịch, xung đột lạc quan, xóa mềm/khôi phục, vai trò/quyền sở hữu, hóa đơn, phản ánh và đặt chỗ; danh sách kiểm tra UAT.

**Điều kiện hoàn thành:** đạt tiêu chí nghiệm thu trong yêu cầu; không còn lỗi nghiêm trọng đã biết.

## Giai đoạn 7 — Triển khai và tài liệu

Cấu hình HTTPS, CORS, bí mật, kết nối Supabase, quy trình triển khai Alembic, luồng seed/demo, hướng dẫn sao lưu/khôi phục, tài liệu người dùng và tài liệu thuyết trình/báo cáo.

**Điều kiện hoàn thành:** triển khai demo và diễn tập khôi phục thành công; bàn giao tài liệu.

## Kiểm soát phạm vi

Không bắt đầu chức năng nâng cao cho đến khi đạt tiêu chí nghiệm thu MVP. Các mục nâng cao gồm cổng thanh toán, so sánh phiên bản trực quan, sơ đồ tầng, tự động đề xuất phòng, email, xuất dữ liệu, phân tích nâng cao, phân quyền chi tiết theo hành động và tự động hóa PITR.
