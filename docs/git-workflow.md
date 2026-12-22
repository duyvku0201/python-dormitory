# Quy trình Git — MVP quản lý ký túc xá

## Nhánh

- `main`: phiên bản cơ sở đã rà soát, tích hợp và có thể demo; không push trực tiếp tính năng sau thiết lập ban đầu.
- Nhánh ngắn: `feat/<module>-<task>`, `fix/<issue>`, `docs/<topic>`, `test/<module>`.
- Mỗi PR là một công việc hoặc thay đổi gắn kết; tạo nhánh từ `main` mới nhất, merge thường xuyên.
- Ví dụ: `feat/applications-atomic-approval`, `test/electricity-billing`, `docs/uat-checklist`.

## Cộng tác hai thành viên

- A phụ trách Flask, DB, migration, service, API và kiểm thử DB.
- B phụ trách frontend JavaScript/HTML/CSS/Bootstrap, kịch bản nghiệm thu, UAT và tài liệu người dùng.
- Mỗi PR có lượt rà soát của thành viên kia; cả hai rà soát mọi migration và thay đổi duyệt/chuyển phòng/thanh toán/khôi phục.
- Trước khi làm UI cho endpoint, thống nhất route, request/response, mã trạng thái, phạm vi vai trò, cách xử lý phiên bản cũ; cập nhật `docs/08-api-specification.md` cùng PR.
- Không chỉnh đồng thời cùng migration/hợp đồng dùng chung. Không viết lại migration đã chia sẻ/áp dụng; thêm migration sửa tiếp theo.

## Commit

Commit nhỏ, dùng câu mệnh lệnh, có tiền tố nhất quán:

- `feat: add atomic application approval`
- `fix: reject stale room updates`
- `test: cover room-month electricity billing`
- `docs: add deployment runbook`

Không gộp thay đổi định dạng không cần thiết, tính năng không liên quan, bí mật hoặc dữ liệu thật.

## Danh sách kiểm tra pull request

- [ ] Nêu ID công việc, mục tiêu, phạm vi, phụ thuộc đã xong.
- [ ] Giữ kiến trúc được duyệt; thay đổi kiến trúc phải xin duyệt trước khi triển khai.
- [ ] Có kiểm thử hành vi mới/cập nhật; kiểm thử mục tiêu và bộ liên quan đều đạt.
- [ ] Có kiểm tra quyền/quyền sở hữu, dữ liệu, ngày-tiền, lỗi phù hợp.
- [ ] Thay đổi nhiều dòng dùng một giao dịch; bản chụp/kiểm toán/sự kiện nguyên tử; ghi từ phiên bản cũ không ghi lịch sử.
- [ ] Migration có kiểm thử nâng cấp, ghi chú hoàn tác, rà soát ràng buộc/chỉ mục và lượt rà soát của cả hai.
- [ ] Không có `.env`, thông tin xác thực, CCCD, dữ liệu sinh viên thật, bản dump cơ sở dữ liệu, token hay service key.
- [ ] Tài liệu/đặc tả API/kiểm thử nghiệm thu được cập nhật nếu hợp đồng đổi.
- [ ] Phản hồi đã xử lý; đính kèm kết quả kiểm tra và bằng chứng nghiệm thu thủ công.

## An toàn migration/database

- Alembic là cách duy nhất đổi schema; commit migration cùng cập nhật model và kiểm thử DB.
- Kiểm thử từ DB rỗng; khi phù hợp, kiểm thử nâng cấp từ revision trước. Chỉ thử hạ cấp ở DB có thể bỏ.
- Không sửa migration đã được thành viên khác kéo/chạy; viết migration sửa lỗi mới.
- Sao lưu/xuất trước khi triển khai migration theo `docs/backup-restore.md`; tách môi trường Supabase dev/test/staging.
- Chỉ dùng dữ liệu kiểm thử/seed tổng hợp; không sao chép dữ liệu sản xuất vào môi trường cục bộ/kiểm thử.

## Merge/phát hành

- Merge qua PR đã rà soát bằng **squash merge**. Cấu hình kho mã phải cho phép squash merge và tắt merge commit/rebase merge để khớp hướng dẫn này.
- Giải quyết xung đột trên nhánh tính năng; chạy lại kiểm thử bị ảnh hưởng sau rebase/merge.
- Chỉ đánh dấu công việc kế hoạch hoàn tất khi có mã, kiểm thử, bằng chứng nghiệm thu và phê duyệt của người rà soát.
- Gắn tag demo `v0.x` sau điều kiện hoàn thành giai đoạn; tag MVP cuối chỉ sau Tasks 24–26 và nghiệm thu đạt.
- Ghi chú phát hành nêu revision schema, thay đổi cấu hình, vấn đề đã biết và hướng dẫn khôi phục.

## Kiểm tra tối thiểu theo thay đổi

| Thay đổi | Kiểm tra trước merge |
|---|---|
| Python service/API | pytest mục tiêu + bộ kiểm thử module; kiểm thử vai trò/giao dịch nếu liên quan |
| SQLAlchemy/Alembic | Migration DB sạch + ràng buộc schema + lượt rà soát migration thứ hai |
| Frontend | Nghiệm thu trình duyệt theo vai trò, lỗi/đang tải/rỗng, kiểm tra assets không chứa bí mật |
| Công thức nghiệp vụ | Dữ liệu kiểm thử đơn vị tính tay + kiểm thử tích hợp liên quan hóa đơn/thanh toán/hợp đồng |
| Quyền/lịch sử | Ma trận vai trò, quyền sở hữu, khả năng xem, ghi phiên bản cũ và khôi phục |
| Tài liệu/cấu hình | Thử thiết lập mới; quét thông tin xác thực và thay đổi kiến trúc không được duyệt |
