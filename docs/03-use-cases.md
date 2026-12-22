# 03. Các trường hợp sử dụng

## 1. Tác nhân

- **Quản trị viên (Administrator):** toàn quyền nghiệp vụ, gán vai trò, xem nhật ký kiểm toán.
- **Người quản lý ký túc xá (Dormitory Manager):** quản lý toàn bộ khu ký túc xá, duyệt nội trú/chuyển phòng, lập hóa đơn, ghi nhận thanh toán, xử lý phản ánh, thông báo, bảng tổng quan, khôi phục dữ liệu/phiên bản.
- **Sinh viên (Student):** tự tạo tài khoản; xem dữ liệu của mình; cập nhật số điện thoại/địa chỉ; đăng ký nội trú; hủy đơn trước khi duyệt; yêu cầu chuyển phòng; gửi/đóng phản ánh; đọc thông báo.
- **Hệ thống (System):** tính hóa đơn, theo dõi ngưỡng 7 ngày, xác định quá hạn và sức chứa; việc hủy hợp đồng sau 7 ngày cần người quản lý xác nhận.

## 2. Sơ đồ trường hợp sử dụng

```mermaid
flowchart LR
  Student[Sinh viên] --> Register((Tạo tài khoản / đăng nhập))
  Student --> Apply((Gửi đơn nội trú))
  Student --> ViewOwn((Xem hồ sơ, phòng, hợp đồng, hóa đơn của mình))
  Student --> Contact((Sửa số điện thoại / địa chỉ))
  Student --> Transfer((Gửi yêu cầu chuyển phòng))
  Student --> Incident((Gửi / đóng phản ánh))
  Student --> Notices((Đọc thông báo))
  Manager[Người quản lý ký túc xá] --> Review((Xét duyệt và phân phòng))
  Manager --> Facility((Quản lý sinh viên / khu / tầng / phòng))
  Manager --> Billing((Tạo hóa đơn / ghi nhận thanh toán))
  Manager --> Checkout((Chuyển phòng / trả phòng / kết thúc hợp đồng))
  Manager --> HandleIncident((Xử lý sự cố / thông báo))
  Manager --> History((Xem / khôi phục phiên bản))
  Admin[Quản trị viên] --> Role((Quản lý tài khoản và vai trò))
  Admin --> Audit((Xem nhật ký kiểm toán))
  Admin --> AllBusiness((Quản lý nghiệp vụ / bảng điều khiển))
  Admin --> History
```

## 3. Luồng chính

### 3.1 Đăng ký và xét duyệt nội trú

1. Sinh viên tự đăng ký tài khoản email và nhập thông tin hồ sơ. Tài khoản hoạt động ngay, vai trò Student.
2. Sinh viên chọn kỳ đang diễn ra và sức chứa mong muốn (4/6/8); một đơn đang hoạt động mỗi kỳ.
3. Hệ thống kiểm tra hạn chế đăng ký do nợ và tạo PENDING.
4. Người quản lý chuyển UNDER_REVIEW, kiểm tra điều kiện, chọn phòng cùng giới tính theo thứ tự ưu tiên khu → tầng → phòng.
5. Khi duyệt, phòng được giữ chỗ; hợp đồng/hóa đơn/đặt chỗ/lịch sử/kiểm toán được tạo nguyên tử. Hợp đồng và việc tính cư dân bắt đầu ngày duyệt.
6. Sinh viên thanh toán đủ trước nhận phòng. Nếu đến ngày duyệt + 7 ngày chưa trả, người quản lý nhận việc cần xác nhận hủy. Khi xác nhận, hợp đồng/đơn thành CANCELLED và phòng được giải phóng.
7. Không có phòng hợp lệ thì REJECTED với lý do; sinh viên có thể nộp đơn lại.

### 3.2 Chuyển phòng

Sinh viên gửi yêu cầu riêng. Người quản lý duyệt. Hệ thống kiểm tra giới tính, sức chứa và trạng thái phòng; đóng phân phòng cũ, mở phân phòng mới, cập nhật hợp đồng, tính chênh lệch phần tiền phòng theo ngày còn lại và ghi kiểm toán/phiên bản trong một giao dịch.

### 3.3 Hóa đơn/điện

- Đầu kỳ: giá phòng chung chia sức chứa tối đa; nước cố định/người/kỳ; phí khác nếu có; thanh toán đủ một lần.
- Hàng tháng: người quản lý nhập chỉ số công tơ; hóa đơn cấp phòng; một đại diện thanh toán toàn hóa đơn; không có chia nợ theo cá nhân.
- Quá hạn: mọi cư dân/đã được xếp vào phòng trong tháng hóa đơn bị ảnh hưởng; người quản lý xác nhận giải phóng hạn chế sau khi hóa đơn được trả.

### 3.4 Trả phòng

Sinh viên đề nghị trực tiếp. Người quản lý xác nhận ngày hiệu lực và đóng hợp đồng. Tiền phòng được hoàn theo tỷ lệ từ ngày duyệt đến cuối kỳ; nước/phí đầu kỳ không hoàn; điện chốt theo công tơ. Khi kỳ hết, người quản lý vẫn phải xác nhận trả phòng.

### 3.5 Phản ánh

SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Người quản lý/quản trị viên xử lý; sinh viên có thể đóng phản ánh của mình nếu không cần nữa. Không mở lại CLOSED; tái diễn tạo phản ánh mới.

## 4. Quyền xem

Sinh viên chỉ xem dữ liệu của mình; sinh viên không xem lịch sử phiên bản. Người quản lý xem/khôi phục lịch sử phiên bản nhưng không được đọc nhật ký kiểm toán. Quản trị viên đọc nhật ký kiểm toán. Cả quản trị viên/người quản lý xem bảng tổng quan.
