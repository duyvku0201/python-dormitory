# 06. Thiết kế phiên bản dữ liệu

## 1. Phạm vi phiên bản

Tạo bản chụp JSONB đầy đủ cho đúng các thực thể có thể thay đổi sau:

1. Hồ sơ sinh viên (Student).
2. Room.
3. Application.
4. Contract.
5. Invoice.

Bản ghi thanh toán và chuyển trạng thái phản ánh là các sự kiện chỉ được ghi thêm. Tài khoản/vai trò người dùng, khu, tầng, đợt, lượt ở phòng, chỉ số điện, hạn chế, thông báo và dữ liệu có thể thay đổi khác có lịch sử kiểm toán/sự kiện nhưng không có bản chụp JSON đầy đủ trong MVP. So sánh trực quan cạnh nhau là chức năng nâng cao; API phải cung cấp phiên bản và cho phép so sánh trường đơn giản.

## 2. Dòng hiện tại, bản chụp, sự kiện kiểm toán

- **Dòng hiện tại:** trạng thái đang dùng cho API/quy tắc nghiệp vụ.
- **Bản chụp:** JSONB bất biến sau mỗi lần tạo/cập nhật/xóa mềm/khôi phục thành công cho năm thực thể; `version_no` kiểu số nguyên theo từng thực thể bắt đầu từ 1 và tăng đúng 1.
- **Sự kiện kiểm toán:** người thực hiện/hành động/thực thể/id/thời gian/lý do/phiên bản trước/mới/tóm tắt thay đổi bất biến. Với thực thể không có bản chụp, tham chiếu phiên bản có thể null; sự kiện nghiệp vụ vẫn có kiểm toán/lịch sử.

## 3. Khái niệm bảng

`entity_versions(id, entity_type, entity_id, version_no, snapshot_schema_version, snapshot_json JSONB, actor_id, reason, created_at)`; duy nhất `(entity_type, entity_id, version_no)`. Bảng hiện tại có `version_id NOT NULL` được SQLAlchemy `version_id_col` và REST `expected_version` sử dụng.

Bản chụp không chứa hash mật khẩu, token phiên, bí mật và giá trị CCCD đầy đủ không cần thiết. Dùng phiên bản schema bản chụp để các thay đổi schema sau này vẫn có thể giải tuần tự hóa dữ liệu cũ.

## 4. Giao dịch cập nhật

1. Xác thực người thực hiện; kiểm tra RBAC/quyền sở hữu và điều kiện nghiệp vụ.
2. Tải dòng hiện tại; so sánh expected_version từ client.
3. Ghi lại trạng thái trước thay đổi đã chuẩn hóa và lý do bắt buộc.
4. Cập nhật bản ghi hiện tại và tăng phiên bản.
5. Thêm bản chụp JSONB tiếp theo cho thực thể có phiên bản và ghi thêm sự kiện kiểm toán trong cùng giao dịch SQLAlchemy.
6. Commit một lần; hoàn tác toàn bộ nếu có xung đột/lỗi ràng buộc/lịch sử.
7. Trả về phiên bản mới. Cập nhật từ phiên bản cũ nhận 409 và phải tải lại/xem xét.

Không cập nhật/xóa hàng loạt qua ORM đối với thực thể có phiên bản vì thao tác này bỏ qua kiểm tra phiên bản ORM theo từng dòng. SQLAlchemy `version_id_col` phát hiện trạng thái cũ khi ORM flush; cập nhật hàng loạt trực tiếp cần xử lý compare-and-swap và lịch sử tường minh ([tài liệu](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

## 5. Lịch sử, so sánh và khôi phục

- Quản trị viên/người quản lý có thể liệt kê bản chụp, xem một bản chụp và yêu cầu so sánh theo ID phiên bản.
- Sinh viên không được đọc lịch sử; sinh viên chỉ đọc hồ sơ/đơn/hợp đồng/trạng thái hóa đơn hiện tại của mình.
- Khôi phục tải bản chụp cũ, kiểm tra quan hệ, sức chứa, trạng thái thanh toán và nghiệp vụ hiện tại, sau đó ghi các giá trị thành phiên bản tiếp theo. Không bao giờ xóa hoặc viết lại bản chụp.
- Bản chụp phòng (Room) dùng cùng cách kiểm tra mã, sức chứa và giới tính như khi sửa phòng. Không thể thay đổi trạng thái vòng đời giao dịch và ngày kết thúc hợp đồng qua khôi phục; dùng quy trình nghiệp vụ tương ứng.
- Mỗi lần khôi phục cần lý do và hành động kiểm toán có `source_version_no`. Không thể khôi phục hóa đơn đã thanh toán về trạng thái chưa thanh toán/đã hủy hoặc thành số tiền khác.
- Không thể đảo ngược hóa đơn/khoản thanh toán đã trả bằng khôi phục bản chụp; dùng hủy/điều chỉnh và sự kiện tài chính bất biến. Quy tắc này là quyết định thiết kế cần người dùng phê duyệt.

## 6. Ví dụ giao dịch

**Sửa phòng v8 → v9:** Người quản lý gửi `expected_version=8` và lý do; phòng hiện tại thành v9, bản chụp v9 và sự kiện kiểm toán liên kết v8→v9 được commit nguyên tử. Nếu thêm kiểm toán thất bại, phòng vẫn ở v8.

**Khôi phục hồ sơ v1 khi hiện tại là v2:** Người quản lý khôi phục giá trị từ v1; bản hiện tại thành v3, bản chụp v1/v2 không đổi; kiểm toán ghi nguồn khôi phục v1.

**Sửa đồng thời:** Người quản lý A và B đọc v5. A lưu v6. Cập nhật của B với phiên bản mong đợi v5 bị xung đột (409), không ghi dở dang kiểm toán/phiên bản.

## 7. Kiểm thử nghiệm thu bắt buộc

Tạo/cập nhật tăng một phiên bản; lỗi hoàn tác toàn bộ; khôi phục tạo phiên bản mới; bản chụp cũ bất biến; có người thực hiện/lý do; sinh viên không truy cập lịch sử; quản lý không truy cập kiểm toán; cập nhật phiên bản cũ trả về xung đột; hóa đơn đã thanh toán không thể xóa sự kiện thanh toán.
