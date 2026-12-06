# 03. Use Cases

## 1. Actors

- **Administrator:** toàn quyền nghiệp vụ, gán role, xem Audit Log.
- **Dormitory Manager:** quản lý toàn bộ khu ký túc xá, duyệt nội trú/chuyển phòng, lập hóa đơn, ghi nhận thanh toán, xử lý incident, thông báo, dashboard, restore dữ liệu/version.
- **Student:** tự tạo tài khoản; xem dữ liệu của mình; cập nhật phone/address; đăng ký nội trú; hủy đơn trước khi duyệt; yêu cầu chuyển phòng; gửi/đóng phản ánh; đọc thông báo.
- **System:** tính hóa đơn, theo dõi ngưỡng 7 ngày, xác định overdue và capacity; việc hủy contract sau 7 ngày cần Manager xác nhận.

## 2. Use Case Diagram

```mermaid
flowchart LR
  Student --> Register((Tạo tài khoản / đăng nhập))
  Student --> Apply((Gửi đơn nội trú))
  Student --> ViewOwn((Xem hồ sơ, phòng, hợp đồng, hóa đơn của mình))
  Student --> Contact((Sửa số điện thoại / địa chỉ))
  Student --> Transfer((Gửi yêu cầu chuyển phòng))
  Student --> Incident((Gửi / đóng phản ánh))
  Student --> Notices((Đọc thông báo))
  Manager[Dormitory Manager] --> Review((Xét duyệt và phân phòng))
  Manager --> Facility((Quản lý sinh viên / khu / tầng / phòng))
  Manager --> Billing((Tạo hóa đơn / ghi nhận thanh toán))
  Manager --> Checkout((Chuyển phòng / trả phòng / kết thúc hợp đồng))
  Manager --> HandleIncident((Xử lý sự cố / thông báo))
  Manager --> History((Xem / khôi phục phiên bản))
  Admin[Administrator] --> Role((Quản lý tài khoản và role))
  Admin --> Audit((Xem Audit Log))
  Admin --> AllBusiness((Quản lý nghiệp vụ / dashboard))
  Admin --> History
```

## 3. Luồng chính

### 3.1 Đăng ký và xét duyệt nội trú

1. Student tự đăng ký tài khoản email và nhập thông tin hồ sơ. Tài khoản active ngay, role Student.
2. Student chọn kỳ đang diễn ra và sức chứa mong muốn (4/6/8); một đơn active mỗi kỳ.
3. Hệ thống kiểm tra hạn chế đăng ký do nợ và tạo PENDING.
4. Manager chuyển UNDER_REVIEW, kiểm tra điều kiện, chọn phòng cùng giới tính theo thứ tự ưu tiên khu → tầng → phòng.
5. Khi duyệt, phòng được giữ chỗ; contract/invoices/reservation/history/audit tạo atomically. Contract và resident counting bắt đầu ngày duyệt.
6. Sinh viên thanh toán đủ trước nhận phòng. Nếu đến ngày duyệt + 7 ngày chưa trả, Manager nhận việc cần xác nhận hủy. Khi xác nhận, contract/application CANCELLED và phòng được giải phóng.
7. Không có phòng hợp lệ thì REJECTED với lý do; sinh viên có thể nộp đơn lại.

### 3.2 Chuyển phòng

Student gửi yêu cầu riêng. Manager duyệt. Hệ thống kiểm tra giới tính, sức chứa và trạng thái phòng; đóng room assignment cũ, mở assignment mới, cập nhật contract, tính chênh lệch phần tiền phòng theo ngày còn lại và ghi audit/version trong một transaction.

### 3.3 Hóa đơn/điện

- Đầu kỳ: room rent common tariff chia capacity tối đa; nước cố định/người/kỳ; phí khác nếu có; thanh toán đủ một lần.
- Hàng tháng: Manager nhập meter readings; invoice room-level; một đại diện thanh toán toàn hóa đơn; không có chia nợ theo cá nhân.
- Quá hạn: mọi cư dân/đã được xếp vào phòng trong tháng bill bị ảnh hưởng; Manager xác nhận giải phóng hạn chế sau khi invoice được trả.

### 3.4 Trả phòng

Student đề nghị trực tiếp. Manager xác nhận ngày hiệu lực và đóng contract. Tiền phòng refund prorata từ ngày duyệt đến cuối kỳ; nước/phí đầu kỳ không refund; điện chốt theo công tơ. Khi kỳ hết, Manager vẫn phải xác nhận checkout.

### 3.5 Incident

SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Manager/Admin xử lý; Student có thể đóng incident của mình nếu không cần nữa. Không reopen CLOSED; tái diễn tạo incident mới.

## 4. Quyền xem

Student chỉ xem dữ liệu của mình; Student không xem lịch sử version. Manager xem/restore lịch sử version nhưng không được đọc Audit Log. Admin đọc Audit Log. Cả Admin/Manager xem dashboard tổng hợp.
