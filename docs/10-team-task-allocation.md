# 10. Phân công công việc nhóm

## Vai trò

### Thành viên A — Phụ trách Backend / Database

- Các module Flask REST, thực thể SQLAlchemy, revision Alembic, tích hợp Supabase.
- Kiểm tra RBAC/quyền sở hữu, các service đăng ký/hợp đồng/phân phòng và chuyển phòng.
- Lập hóa đơn, chỉ số điện, sự kiện thanh toán, hạn chế đăng ký.
- Bản chụp phiên bản, ranh giới giao dịch, khóa lạc quan, các service kiểm toán và xóa mềm.
- Kiểm thử Backend/API/DB và ghi chú triển khai/sao lưu.

### Thành viên B — Phụ trách Frontend / QA

- Frontend JavaScript/HTML/CSS/Bootstrap riêng và API client.
- Màn hình xác thực/hồ sơ, bảng/tìm kiếm/lọc, biểu mẫu và kiểm tra dữ liệu.
- Quy trình của người quản lý: xét duyệt/phân phòng, hợp đồng/chuyển phòng, hóa đơn, phản ánh/thông báo, bảng tổng quan, thùng rác/lịch sử.
- Kịch bản kiểm thử nghiệm thu, QA/UAT thủ công, hướng dẫn sử dụng, demo và ảnh chụp màn hình.

## Trách nhiệm chung

- Cả hai rà soát PR và migration; cùng tham gia rà soát hợp đồng API và thiết kế.
- Thành viên B rà soát hành vi phân quyền/phản hồi backend; thành viên A rà soát trạng thái UI và các trường hợp biên.
- Phối hợp xử lý các luồng giao dịch rủi ro cao (duyệt, chuyển phòng, hạn chế thanh toán, khôi phục).
- Mỗi thành viên cần có khả năng chạy toàn bộ dự án và giải thích cách bảo vệ dữ liệu cốt lõi.

## Phân công theo giai đoạn

| Giai đoạn | Thành viên A | Thành viên B |
|---|---|---|
| Phân tích/thiết kế | Rà soát ERD, giao dịch/phiên bản/kiểm toán | Use case, nghiệm thu, luồng frontend |
| Khởi tạo | Flask, cấu hình, SQLAlchemy/Alembic, DB phát triển | Khung Bootstrap, API client, quy ước Git |
| Backend | Module xác thực, cơ sở vật chất, đăng ký, hóa đơn, lịch sử | Rà soát hợp đồng API, dữ liệu kiểm thử, hỗ trợ tích hợp |
| Frontend | Ổn định API và ngữ nghĩa lỗi | Màn hình, biểu mẫu, bảng, biểu đồ, điều hướng theo vai trò |
| Trực quan hóa dữ liệu | Endpoint tổng hợp/tính toán | Kiểm tra biểu đồ và bảng tổng quan |
| QA | Kiểm thử DB/service/đồng thời | Nghiệm thu API/UI, kiểm thử hồi quy và UAT |
| Triển khai/tài liệu | Triển khai backend, migration, sao lưu/khôi phục | Tài liệu người dùng, demo và báo cáo |

## Phối hợp qua Git

- `main` chỉ chứa công việc đã tích hợp và rà soát.
- Dùng nhánh ngắn: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>`.
- Mỗi thay đổi gắn kết có một PR; yêu cầu đồng đội rà soát. Migration cần nêu ảnh hưởng đến schema và ghi chú hoàn tác.
- Giữ PR nhỏ và merge thường xuyên. Không bao giờ commit `.env`, thông tin xác thực, CCCD hoặc bản dump cơ sở dữ liệu sản xuất.
- Dùng dữ liệu tổng hợp trong ảnh chụp/demo. Đánh tag các bản phát hành theo mốc sau khi kiểm tra nghiệm thu.
