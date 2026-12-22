# 11. Rà soát thiết kế cơ sở dữ liệu

Bản rà soát này bổ sung cho [ERD](05-database-erd.md) và [thiết kế phiên bản](06-data-versioning.md).

## Khóa chính và khóa ngoại

- Khóa chính UUID đơn giản hóa tham chiếu giữa tài khoản, thực thể nghiệp vụ, phiên bản, kiểm toán và sự kiện.
- Khóa ngoại bảo toàn quan hệ sinh viên/đơn/hợp đồng/phòng/hóa đơn. Dùng `ON DELETE RESTRICT`; lịch sử nghiệp vụ không bao giờ bị xóa bằng xóa cứng dây chuyền.
- Khóa ngoại người thực hiện chỉ có thể null đối với hành động hệ thống hoặc dòng kiểm toán được giữ lại sau khi tài khoản bị xóa mềm; bản chụp người thực hiện nên giữ định danh tài khoản ổn định.

## Ràng buộc duy nhất và kiểm tra

- Email duy nhất không phân biệt hoa thường; `student_code` và CCCD duy nhất; mã cơ sở vật chất duy nhất trong đối tượng cha; `(room_id, billing_month, invoice_type)` duy nhất; `(entity_type, entity_id, version_no)` duy nhất.
- Chỉ mục duy nhất từng phần cho đơn có trạng thái PENDING/UNDER_REVIEW/APPROVED theo từng sinh viên/đợt.
- Kiểm tra: sức chứa thuộc 4/6/8; tiền và kWh không âm; ngày theo đúng thứ tự; `paid_at` tồn tại khi và chỉ khi đã thanh toán; hóa đơn có đúng một đối tượng thanh toán; chỉ số cuối >= chỉ số đầu.
- Định danh duy nhất vẫn được dành riêng cho bản ghi đã xóa mềm để tránh xung đột khi khôi phục.
- Chênh lệch do chuyển phòng/trả phòng sớm dùng các dòng điều chỉnh tài chính riêng (CHARGE/REFUND) kèm lý do và trạng thái quyết toán; không ghi lại các sự kiện thanh toán đã trả.

## Chỉ mục

Đánh chỉ mục cột khóa ngoại và các trường dùng để phân quyền/lọc: email chuẩn hóa, student_code, CCCD; đối tượng cha/trạng thái cơ sở vật chất; sinh viên/đợt/trạng thái đơn; sinh viên/trạng thái hợp đồng; phòng/sinh viên/trạng thái/ngày đến hạn hóa đơn; trạng thái/created_at phản ánh; thực thể/thời gian/người thực hiện kiểm toán; thực thể/id/số phiên bản. Tránh chỉ mục GIN trên bản chụp trừ khi bằng chứng truy vấn cho thấy cần tìm kiếm JSONB.

## Bản chụp JSONB

Chỉ Student, Room, Application, Contract, Invoice có bản chụp JSON đầy đủ. Bản chụp chứa các trường nghiệp vụ an toàn và `snapshot_schema_version`; không chứa mật khẩu/bí mật phiên. Các cột hiện tại vẫn được chuẩn hóa và có thể truy vấn; JSONB là lịch sử, không phải cơ sở dữ liệu hiện tại thứ hai.

## Đánh số phiên bản và xử lý đồng thời

Dùng `version_id` khác null trên các dòng hiện tại có phiên bản và bộ đếm phiên bản ORM. Trong một giao dịch, khóa/đọc phiên bản hiện tại, kiểm tra `expected_version` từ client, tăng phiên bản, thêm bản chụp/kiểm toán rồi commit. Chỉ mục phiên bản duy nhất ngăn số phiên bản trùng lặp. Các dòng không có phiên bản vẫn có lịch sử kiểm toán/sự kiện.

## Toàn vẹn tham chiếu và khôi phục

Khi khôi phục, kiểm tra đối tượng cha đang hoạt động, mã duy nhất chưa được dùng, sức chứa hợp lệ, không có xung đột đang hoạt động và các quy tắc hợp đồng/tài chính. Nếu vi phạm ràng buộc, hoàn tác dòng hiện tại và mọi thay đổi lịch sử. Lịch sử hóa đơn/thanh toán là bất biến; việc sửa sai dùng hủy/điều chỉnh.

## Ví dụ tranh chấp sức chứa

Phòng có sức chứa 4 đang có 3 người ở/chỗ đặt trước. Hai người quản lý đồng thời duyệt các sinh viên khác nhau. Nếu chỉ kiểm tra trước, cả hai giao dịch có thể cùng thấy số 3. Khóa dòng phòng (hoặc dùng bộ đếm đặt chỗ nguyên tử có kiểm tra), sau đó đếm/kiểm tra lại và tạo đúng một chỗ đặt; giao dịch thứ hai phải chọn phòng khác hoặc từ chối. Bất biến này tách biệt với sửa dòng bằng khóa lạc quan vì nó liên quan đến nhiều dòng sinh viên/đơn.

## Các kịch bản xác minh đề xuất

1. Mã sinh viên/CCCD trùng bị từ chối tại ranh giới DB.
2. Hai đơn đang hoạt động bị từ chối bởi chỉ mục duy nhất từng phần.
3. Phân bổ đồng thời chỗ cuối không thể vượt sức chứa.
4. Lỗi thêm kiểm toán khiến thay đổi nghiệp vụ và bản chụp JSONB được hoàn tác.
5. Khôi phục mã phòng trùng thất bại mà không để lại thay đổi một phần.
6. Phiên bản ORM cũ gây xung đột; API ánh xạ sang HTTP 409.
7. Không thể xóa hoặc ghi đè sự kiện thanh toán bằng cách khôi phục bản chụp hóa đơn cũ.
