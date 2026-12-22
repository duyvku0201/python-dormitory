# Thiết kế hệ thống quản lý ký túc xá

**Trạng thái:** Bản nháp để người dùng duyệt. Chưa triển khai mã nguồn.  
**Ngày:** 2026-12-06  
**Đề tài:** Xây dựng website quản lý và giám sát hoạt động ký túc xá sử dụng Flask và Supabase

## 1. Mục tiêu và bối cảnh

Xây dựng hệ thống client-server cho nhóm hai sinh viên, phục vụ Quản trị viên, Người quản lý và Sinh viên. MVP ưu tiên luồng nội trú, quản lý phòng, hóa đơn thủ công, cùng cơ chế phiên bản dữ liệu, xóa mềm, khôi phục, nhật ký kiểm toán, giao dịch và khóa lạc quan. Dễ triển khai và giải thích trong đồ án; không dùng Node.js, Prisma hoặc ORM ngoài hệ Python.

Frontend là ứng dụng JavaScript/HTML/CSS/Bootstrap độc lập, gọi REST API của Flask. Backend Flask là nơi duy nhất truy cập PostgreSQL Supabase qua SQLAlchemy. Alembic quản lý schema. Pandas/NumPy/Matplotlib dùng cho tổng hợp và trực quan hóa báo cáo trong backend.

## 2. Phạm vi

### MVP

- Đăng nhập/đăng ký bằng email; tài khoản mới hoạt động ngay với vai trò Sinh viên. Không có quên mật khẩu trong MVP. Chỉ Quản trị viên gán vai trò Người quản lý.
- Quản lý sinh viên, khu (tương đương tòa nhà), tầng, phòng; lọc/tìm kiếm; trạng thái phòng; xóa mềm/khôi phục theo điều kiện.
- Đăng ký nội trú, xét duyệt, phân phòng, tạo hợp đồng, chuyển phòng có duyệt, trả phòng trực tiếp và kết thúc hợp đồng.
- Hóa đơn tiền phòng, nước, điện và khoản phí; ghi nhận thanh toán thủ công toàn phần, không tích hợp ngân hàng.
- Phản ánh sự cố, thông báo toàn sinh viên, bảng tổng quan cơ bản.
- Snapshot phiên bản, lịch sử phiên bản, khôi phục phiên bản thành phiên bản mới, kiểm toán chỉ ghi thêm, khóa lạc quan, giao dịch nguyên tử.
- Trường hợp kiểm thử và tiêu chí nghiệm thu cho từng luồng MVP (tài liệu, không phải mã kiểm thử trong giai đoạn này).

### Nâng cao, ngoài MVP

So sánh trực quan hai phiên bản; mặt bằng phòng; đề xuất phòng tự động; cổng thanh toán; xuất Excel/PDF; bảng tổng quan nâng cao; email tự động; phân quyền chi tiết từng hành động; backup/PITR tự động nâng cao.

### Ngoài phạm vi theo lựa chọn đã thống nhất

Không thu hồ sơ giấy tờ phức tạp; không xử lý trả phòng sớm online; không có tài khoản nhân viên kỹ thuật; không cho thanh toán từng phần; không cung cấp khôi phục mật khẩu qua email.

## 3. Các quyết định đã thống nhất

1. **Kiến trúc:** Flask REST API và frontend JavaScript/Bootstrap tách riêng; không Node.js. API backend kết nối PostgreSQL Supabase bằng SQLAlchemy.
2. **Tài khoản/hồ sơ:** Khi tự đăng ký, Sinh viên nhập email, mật khẩu, student_code, CCCD, full_name, date_of_birth, gender, phone_number, address, faculty, class_name và academic_year. Tài khoản hoạt động ngay; không có kiểm tra giấy tờ/tích hợp danh sách sinh viên. Email, student_code, CCCD phải duy nhất. Không có quên mật khẩu trong MVP.
3. **Vai trò:** Quản trị viên quản lý tài khoản/vai trò, nghiệp vụ toàn hệ thống và xem kiểm toán; Người quản lý vận hành toàn bộ khu/tầng/phòng, không xem kiểm toán; Sinh viên chỉ đọc dữ liệu hiện hành của mình, tự sửa số điện thoại/địa chỉ, gửi đăng ký/chuyển phòng/phản ánh và xem thông tin liên quan của mình.
4. **Đăng ký:** Một đơn nội trú đang hiệu lực tối đa mỗi sinh viên/kỳ; đơn REJECTED/CANCELLED có thể nộp lại. Chuyển phòng là luồng riêng. Đơn chỉ dùng profile sẵn có, kỳ lưu trú và sức chứa mong muốn 4/6/8; không thu giấy tờ phức tạp.
5. **Duyệt/phân phòng:** Khi duyệt, phòng được giữ chỗ, hợp đồng và hóa đơn đầu kỳ được tạo, hợp đồng tính từ ngày duyệt. Phải thanh toán trước khi nhận phòng. Sau 7 ngày chưa trả, hệ thống cho biết đủ điều kiện hủy nhưng Người quản lý phải xác nhận hủy; khi xác nhận, hợp đồng và đơn thành CANCELLED, phòng được giải phóng.
6. **Phòng:** Khu > tầng > phòng. Chỉ sinh viên cùng giới tính ở chung phòng. Ưu tiên khu phù hợp giới tính, rồi tầng, cuối cùng phòng. Có thể chọn sức chứa khác nguyện vọng, không cần sinh viên chấp thuận; ưu tiên 4/6/8 như yêu cầu nếu còn chỗ. Không tìm được phòng cùng giới tính thì từ chối và lưu lý do.
7. **Chuyển phòng:** Sinh viên yêu cầu; Người quản lý duyệt; có hiệu lực và cập nhật hợp đồng ngay khi duyệt; có thể chuyển tới phòng còn chỗ nhưng không được khác giới. Chênh lệch phần tiền sinh viên chịu (giá phòng chia sức chứa tối đa) tính theo số ngày còn lại, thu thêm hoặc hoàn lại.
8. **Kết thúc lưu trú:** Trả phòng sớm thực hiện trực tiếp. Người quản lý xác nhận trả phòng/kết thúc hợp đồng; có thể chấm dứt vì hết hạn hoặc vi phạm. Vi phạm cần lý do và ngày hiệu lực. Tiền phòng hoàn theo số ngày còn lại; nước và phí đầu kỳ không hoàn; điện chốt bằng chỉ số công tơ lúc trả.
9. **Giá và thanh toán:** Mọi phòng dùng cùng một giá phòng/kỳ; phần mỗi sinh viên chịu chia theo sức chứa tối đa. Nước là phí cố định mỗi sinh viên/kỳ, giống nhau mọi khu/phòng. Hai mức này không đổi giữa kỳ. Điện tính riêng theo phòng/tháng, một giá/kWh, chỉ số đầu/cuối do Người quản lý nhập; đổi giá điện chỉ từ tháng sau. Tiền phòng/nước/phí thu đủ đầu kỳ; điện thu hàng tháng. Không thanh toán một phần. Chỉ Người quản lý ghi nhận ngày thanh toán; không lưu phương thức. Hạn thanh toán do Người quản lý đặt khi tạo hóa đơn; hợp đồng đầu kỳ có ngưỡng xử lý hủy 7 ngày.
10. **Công nợ điện:** Hóa đơn điện gắn phòng/tháng, không gán nợ cá nhân. Hóa đơn chưa thanh toán quá hạn có thể cảnh báo/hạn chế đăng ký kỳ sau cho tất cả sinh viên lưu trú trong tháng đó. Sau khi trả, Người quản lý xác nhận gỡ hạn chế.
11. **Sự cố:** SUBMITTED > RECEIVED > IN_PROGRESS > RESOLVED > CLOSED. Người quản lý hoặc Quản trị viên cập nhật; Sinh viên có thể tự đóng phản ánh. CLOSED không mở lại; sự cố tái diễn gửi mới.
12. **Thông báo/bảng tổng quan:** Quản trị viên và Người quản lý tạo thông báo gửi toàn bộ sinh viên; hai vai trò này xem bảng tổng quan tổng hợp.
13. **Phiên bản:** Snapshot JSONB chỉ cho hồ sơ Sinh viên, Room, Application, Contract, Invoice. Thanh toán, chuyển trạng thái phản ánh và các thực thể có thể thay đổi ngoài phạm vi ảnh chụp có lịch sử kiểm toán/sự kiện chỉ ghi thêm. Mọi thay đổi lưu người thực hiện, thời gian, lý do và sự kiện kiểm toán cùng giao dịch. Quản trị viên và Người quản lý xem/khôi phục các ảnh chụp; Sinh viên chỉ xem dữ liệu hiện hành của mình.
14. **Xóa mềm:** Thùng rác dành cho dữ liệu chủ người dùng/sinh viên, khu, tầng, phòng. Không xóa mềm giao dịch (đơn, hợp đồng, hóa đơn, thanh toán, phản ánh); xử lý bằng trạng thái/hủy/điều chỉnh và kiểm toán. Không xóa Sinh viên có hợp đồng hiệu lực; không xóa Room có người/hợp đồng; không xóa Khu/Tầng khi có phòng hoạt động bên dưới. Mã định danh vẫn duy nhất kể cả đã xóa mềm; khôi phục phải kiểm tra ràng buộc.
15. **Đồng thời:** Khóa lạc quan; nếu máy khách gửi phiên bản cũ thì từ chối cập nhật, yêu cầu tải lại. Thay đổi bản ghi hiện hành, ảnh chụp (nếu thuộc phạm vi phiên bản) và kiểm toán nằm trong một giao dịch; lỗi thì hoàn tác tất cả.

## 4. Yêu cầu chức năng

| ID | Yêu cầu |
|---|---|
| FR-01 | Tạo tài khoản bằng email/mật khẩu; profile gồm mã SV, CCCD, họ tên, ngày sinh, giới tính, điện thoại, địa chỉ, khoa, lớp, khóa. Mã SV và CCCD duy nhất. |
| FR-02 | Đăng nhập/đăng xuất; vai trò mặc định là Sinh viên; chỉ Quản trị viên nâng vai trò thành Người quản lý. |
| FR-03 | Quản lý hồ sơ sinh viên; Sinh viên chỉ tự sửa điện thoại/địa chỉ. Người quản lý/Quản trị viên CRUD trong phạm vi được cấp. |
| FR-04 | Quản lý Khu/Tầng/Phòng; capacity 4/6/8; gender designation và trạng thái. AVAILABLE/FULL tự tính; Người quản lý có thể đặt MAINTENANCE. |
| FR-05 | Người quản lý thiết lập kỳ có ngày bắt đầu/kết thúc và giá; sinh viên đăng ký bất kỳ lúc nào trong kỳ nếu còn chỗ. |
| FR-06 | Đơn trạng thái PENDING, UNDER_REVIEW, APPROVED, REJECTED, CANCELLED; từ chối có lý do; một đơn có hiệu lực cho mỗi sinh viên trong mỗi kỳ. |
| FR-07 | Người quản lý duyệt và chọn phòng; không xếp khác giới; không còn phòng hợp lệ thì từ chối có lý do. Duyệt tạo hợp đồng và hóa đơn, giữ chỗ. |
| FR-08 | Hợp đồng, hóa đơn đầu kỳ; unpaid 7 ngày thì Người quản lý được nhắc xác nhận hủy; xác nhận hủy contract + application và giải phóng chỗ. |
| FR-09 | Yêu cầu chuyển phòng được Người quản lý duyệt; cập nhật contract, đóng assignment cũ/mở assignment mới, tạo adjustment chênh lệch theo ngày còn lại. |
| FR-10 | Trả phòng sớm trực tiếp; Người quản lý ghi nhận ngày hiệu lực, tính hoàn tiền phòng, chốt điện, kết thúc hợp đồng. Hết hạn cần Người quản lý xác nhận. |
| FR-11 | Hóa đơn phòng/nước/phí đầu kỳ thu đủ một lần; hóa đơn điện mỗi phòng/tháng theo chênh lệch công tơ × đơn giá. |
| FR-12 | Người quản lý ghi nhận thanh toán toàn phần và ngày thanh toán. Hạn thanh toán được Người quản lý nhập. |
| FR-13 | Theo dõi nợ phòng/tháng; tạo hạn chế đăng ký cho mọi cư dân có thời gian ở trùng tháng đó; Người quản lý xác nhận gỡ sau khi thanh toán. |
| FR-14 | Trạng thái/sự kiện phản ánh, Sinh viên tạo/đóng phản ánh của mình; Người quản lý/Quản trị viên xử lý và đóng. |
| FR-15 | Thông báo toàn sinh viên; bảng tổng quan: số SV có hợp đồng hiệu lực hoặc giữ chỗ; tỷ lệ lấp đầy gồm chỗ đặt trên tổng sức chứa phòng hoạt động (loại MAINTENANCE); phòng trống là phòng còn sức chứa; thanh toán PAID/UNPAID/OVERDUE; tổng đã thu theo `paid_at` trong khoảng ngày. |
| FR-16 | Xem lịch sử phiên bản, so sánh hai phiên bản trong API (UI so sánh trực quan là nâng cao), khôi phục thành phiên bản mới. |
| FR-17 | Thùng rác/khôi phục cho bản ghi dữ liệu chủ phù hợp; kiểm tra ràng buộc nghiệp vụ. |
| FR-18 | Kiểm toán chỉ ghi thêm; chỉ Quản trị viên đọc; không có API sửa/xóa. |
| FR-19 | Tìm kiếm/lọc cơ bản trên sinh viên, phòng, đơn, hóa đơn, phản ánh. |
| FR-20 | Mỗi luồng MVP có trường hợp nghiệm thu/kiểm thử; xử lý đồng thời và hoàn tác được kiểm tra. |

## 5. Yêu cầu phi chức năng

- **NFR-01 Bảo mật:** băm mật khẩu an toàn; HTTPS; bí mật chỉ lưu trong môi trường backend; kiểm tra vai trò/quyền sở hữu trên mọi API; kiểm tra dữ liệu đầu vào; câu lệnh chuẩn bị sẵn/ORM; CSRF nếu xác thực bằng cookie; giới hạn tần suất đăng nhập ở backend/reverse proxy nếu khả thi.
- **NFR-02 Riêng tư:** CCCD, ngày sinh, thông tin liên hệ chỉ trả cho vai trò có quyền; Sinh viên chỉ xem hồ sơ của mình; không đưa bí mật/CCCD đầy đủ vào nhật ký.
- **NFR-03 Toàn vẹn:** khóa ngoại, ràng buộc duy nhất, kiểm tra và giao dịch; không xóa vĩnh viễn bản ghi nghiệp vụ quan trọng.
- **NFR-04 Tính nhất quán lịch sử:** ảnh chụp, bản hiện hành và kiểm toán được ghi cùng giao dịch; không thiếu phiên bản hoặc kiểm toán.
- **NFR-05 Đồng thời:** mọi cập nhật nghiệp vụ truyền `expected_version`; cập nhật phiên bản cũ nhận HTTP 409.
- **NFR-06 Dễ bảo trì:** backend Flask theo mô-đun, REST JSON, migration Alembic được rà soát; frontend dùng JavaScript/Bootstrap; không thêm bộ công cụ Node.
- **NFR-07 Khả dụng đồ án:** hướng dẫn cài đặt, migration, tạo dữ liệu mẫu, chạy cục bộ, triển khai và khôi phục.
- **NFR-08 Khả năng kiểm thử:** kiểm thử giao dịch nghiệp vụ ở tầng dịch vụ; kiểm thử vai trò/quyền sở hữu qua API; kiểm thử ràng buộc/đồng thời trên cơ sở dữ liệu.
- **NFR-09 Hiệu năng:** lập chỉ mục cho mọi khóa ngoại/khóa lọc; phân trang danh sách; bảng tổng quan tổng hợp bằng truy vấn có chỉ mục; mục tiêu đồ án <2 giây cho danh sách/bảng tổng quan trên dữ liệu mẫu (đo ở môi trường demo, không cam kết quy mô sản xuất).

## 6. Tác nhân và quyền

| Hành động | Quản trị viên | Người quản lý | Sinh viên |
|---|---:|---:|---:|
| Gán/nâng vai trò, quản lý tài khoản | Có | Không | Không |
| Quản lý ký túc xá/sinh viên/khu/phòng | Có | Có, toàn bộ khu | Chỉ sửa điện thoại/địa chỉ của mình |
| Đăng ký, xem, hủy đơn trước duyệt | Không thay mặt Sinh viên nếu không cần xử lý | Duyệt/từ chối | Có, dữ liệu của mình |
| Duyệt/xếp/chuyển phòng/trả phòng | Có | Có | Gửi yêu cầu chuyển; trả sớm trực tiếp |
| Tạo/cấu hình hóa đơn và giá | Có | Có | Xem hóa đơn/thanh toán của mình |
| Ghi nhận thanh toán | Không | Có | Không |
| Xử lý phản ánh | Có | Có | Tạo/xem/đóng phản ánh của mình |
| Thông báo/bảng tổng quan | Có | Có | Xem thông báo; không xem bảng tổng quan tổng |
| Xem/khôi phục phiên bản | Có | Có | Không; chỉ xem dữ liệu hiện tại của mình |
| Khôi phục dữ liệu xóa mềm | Tất cả | Dữ liệu nghiệp vụ toàn khu ký túc xá | Không |
| Đọc nhật ký kiểm toán | Có | Không | Không |

Nhật ký kiểm toán ghi cả người thực hiện là Quản trị viên/Người quản lý/Sinh viên/Hệ thống; chỉ Quản trị viên truy cập API đọc. Hạn chế đăng ký do công nợ áp dụng trên sinh viên liên quan, không phải quyền sửa công nợ cá nhân.

## 7. Sơ đồ trường hợp sử dụng

```mermaid
flowchart LR
  S[Sinh viên] --> U1((Đăng ký/đăng nhập))
  S --> U2((Gửi đơn nội trú))
  S --> U3((Xem dữ liệu của mình))
  S --> U4((Gửi yêu cầu chuyển phòng))
  S --> U5((Gửi/đóng phản ánh))
  S --> U6((Sửa điện thoại/địa chỉ))
  M[Người quản lý ký túc xá] --> U7((Duyệt và xếp phòng))
  M --> U8((Quản lý phòng/hợp đồng))
  M --> U9((Lập hóa đơn/ghi nhận thanh toán))
  M --> U10((Xử lý phản ánh/thông báo))
  M --> U11((Xem lịch sử/khôi phục phiên bản))
  A[Quản trị viên] --> U12((Quản lý vai trò/tài khoản))
  A --> U13((Xem nhật ký kiểm toán))
  A --> U14((Bảng điều khiển và cấu hình))
  A --> U7
  A --> U8
  A --> U9
  A --> U10
```

## 8. Kiến trúc Client-Server

```mermaid
flowchart LR
  Browser[JavaScript + HTML/CSS/Bootstrap SPA] -->|HTTPS REST JSON| API[Flask REST API]
  API --> Auth[Xác thực / phân quyền / quyền sở hữu]
  API --> Services[Dịch vụ nghiệp vụ]
  Services --> ORM[SQLAlchemy ORM]
  ORM --> DB[(Supabase PostgreSQL)]
  Services --> Reports[Pandas / NumPy / Matplotlib]
  DB --> Migrations[Migration Alembic]
  Services --> Hist[Ảnh chụp phiên bản và sự kiện kiểm toán]
```

### Ranh giới module backend

`auth/accounts`, `students`, `facilities`, `periods`, `applications`, `contracts/room_assignments`, `billing/payments`, `incidents`, `announcements`, `dashboard/reports`, `history/audit`. Mỗi tuyến chỉ xác thực, kiểm tra và tuần tự hóa dữ liệu; dịch vụ thực hiện nghiệp vụ; repository/SQLAlchemy quản lý truy vấn. Không để tuyến cập nhật trực tiếp đối tượng ORM mà bỏ qua ảnh chụp/kiểm toán.

### Xác thực API

Thiết kế mặc định dùng cookie phiên `Secure`, `HttpOnly`, `SameSite` và mã CSRF vì frontend tách riêng. Chỉ cho phép nguồn frontend đã cấu hình qua CORS; không dùng ký tự đại diện kèm thông tin xác thực. Nếu bản demo cần nguồn khác, dùng danh sách cho phép chính xác và bật thông tin xác thực. Mật khẩu được băm một chiều; áp dụng khóa tài khoản và giới hạn tần suất đơn giản. Chức năng quên mật khẩu không thuộc MVP.

Frontend không kết nối Supabase Data API và không chứa mật khẩu cơ sở dữ liệu hoặc khóa dịch vụ. Flask giữ thông tin bí mật trên máy chủ. Khi triển khai khác nguồn, danh sách cho phép CORS, domain/SameSite/Secure của cookie và CSRF phải khớp; phương án minh họa đơn giản là triển khai cùng trang hoặc tên miền con tin cậy.

## 9. Luồng nghiệp vụ chính

### 9.1 Đăng ký nội trú và duyệt

1. Sinh viên chọn kỳ đang diễn ra và sức chứa mong muốn 4/6/8; hồ sơ tự lấy từ tài khoản.
2. Hệ thống kiểm tra không có đơn hiệu lực khác trong kỳ và không có hạn chế đăng ký.
3. Tạo PENDING; Người quản lý chuyển UNDER_REVIEW.
4. Người quản lý chọn phòng còn chỗ, không MAINTENANCE, không khác giới; ưu tiên khu, tầng, phòng theo quy định giới tính; sức chứa khác có thể được chọn. Nếu không có phòng hợp lệ, REJECTED kèm lý do.
5. Khi duyệt, trong cùng giao dịch: khóa/kiểm tra sức chứa, tạo đơn APPROVED, hợp đồng PENDING_PAYMENT bắt đầu ngày duyệt, đặt chỗ phân phòng, hóa đơn tiền phòng/nước/phí, ảnh chụp, kiểm toán. Chỗ đặt chiếm sức chứa và được tính là người lưu trú khi lập hóa đơn điện, kể cả khi chưa thanh toán.
6. Sinh viên thanh toán đủ trước khi nhận phòng. Người quản lý ghi nhận ngày thanh toán; hệ thống cho phép nhận phòng sau đó. Thời gian hợp đồng và việc tính cư trú cho hóa đơn điện vẫn bắt đầu từ ngày duyệt.
7. Tại ngày duyệt + 7 ngày chưa đủ tiền, hệ thống hiển thị cần xử lý hủy; Người quản lý xác nhận. Giao dịch cập nhật hợp đồng/đơn thành CANCELLED, giải phóng phân phòng, hủy hóa đơn theo trạng thái, ghi phiên bản+kiểm toán.

### 9.2 Chuyển phòng

Sinh viên tạo yêu cầu chuyển phòng. Người quản lý duyệt và hệ thống kiểm tra giới tính/sức chứa/trạng thái. Cùng giao dịch đóng phân phòng cũ, mở phân phòng mới, cập nhật hợp đồng/phiên bản, tạo khoản điều chỉnh/hoàn phần chênh lệch tiền phòng theo ngày còn lại, ghi kiểm toán. Chỉ thực hiện khi phiên bản hiện hành khớp.

### 9.3 Hóa đơn và trả phòng

Mọi phòng dùng cùng một giá phòng/kỳ; phần tiền của mỗi sinh viên = giá phòng/kỳ ÷ sức chứa tối đa. Tiền nước = đơn giá cố định/sinh viên/kỳ. Hóa đơn điện phòng = (end_reading - start_reading) × unit_price. Tháng có đúng một đơn giá; đơn giá mới bắt đầu tháng kế tiếp.

Hóa đơn tiền phòng/nước/phí tạo lúc duyệt, hạn thanh toán đặt bởi Người quản lý nhưng hợp đồng có ngưỡng xử lý 7 ngày. Điện tạo hằng tháng, gắn room_id/month; một sinh viên đại diện trả toàn hóa đơn phòng nhưng hệ thống chỉ ghi hóa đơn/thanh toán ở cấp phòng, không chia tiền hoặc ghi nợ cho cá nhân. Lưu ảnh chụp danh sách cư dân/được xếp ở phòng có thời gian trùng tháng (kể cả đang đặt chỗ) để nếu hóa đơn quá hạn thì tạo hạn chế đăng ký cho tất cả. Người quản lý ghi thanh toán toàn phần và ngày; sau khi thanh toán Người quản lý xác nhận gỡ hạn chế.

Khi trả sớm, Người quản lý nhập ngày hiệu lực sau tiếp nhận trực tiếp. Tiền phòng hoàn = tiền phòng đã thu × số ngày còn lại / (ngày duyệt đến ngày kết thúc kỳ); nước/phí đầu kỳ không hoàn; điện chốt theo công tơ khi trả. Kỳ hạn hết không tự đóng: Người quản lý xác nhận trả phòng/hoàn tất hợp đồng.

### 9.4 Phản ánh và thông báo

Chuyển trạng thái phản ánh: SUBMITTED → RECEIVED → IN_PROGRESS → RESOLVED → CLOSED. Người quản lý/Quản trị viên ghi sự kiện; Sinh viên có thể đóng phản ánh của mình nếu không cần nữa. Không mở lại CLOSED. Thông báo do Quản trị viên/Người quản lý tạo và gửi toàn sinh viên; gửi trong ứng dụng web, không email.

## 10. ERD (logic)

```mermaid
erDiagram
  USER_ACCOUNT ||--o| STUDENT : owns
  ZONE ||--o{ FLOOR : contains
  FLOOR ||--o{ ROOM : contains
  STUDENT ||--o{ APPLICATION : submits
  STAY_PERIOD ||--o{ APPLICATION : targets
  APPLICATION ||--o| CONTRACT : creates
  STUDENT ||--o{ CONTRACT : signs
  CONTRACT ||--o{ ROOM_STAY : assigned
  ROOM ||--o{ ROOM_STAY : hosts
  CONTRACT ||--o{ INVOICE : billed
  ROOM ||--o{ INVOICE : electricity
  INVOICE ||--o{ PAYMENT_EVENT : settled_by
  INVOICE ||--o{ FINANCIAL_ADJUSTMENT : adjusted_by
  INVOICE ||--o{ FINANCIAL_ADJUSTMENT : adjusted_by
  INVOICE ||--o{ BILL_RESIDENT : affects
  STUDENT ||--o{ BILL_RESIDENT : was_present
  ROOM ||--o{ METER_READING : measures
  STUDENT ||--o{ INCIDENT : reports
  INCIDENT ||--o{ INCIDENT_EVENT : history
  USER_ACCOUNT ||--o{ ANNOUNCEMENT : authors
  ANNOUNCEMENT ||--o{ ANNOUNCEMENT_READ : read_state
  STUDENT ||--o{ ANNOUNCEMENT_READ : reads
  USER_ACCOUNT ||--o{ AUDIT_EVENT : acts
  AUDIT_EVENT ||--o{ ENTITY_VERSION : references
```

### Trách nhiệm của các thực thể

| Bảng | Trách nhiệm | Phiên bản / xóa |
|---|---|---|
| `user_accounts` | email, password_hash, role, status, vô hiệu hóa phiên | Xóa mềm; chỉ có lịch sử kiểm toán |
| `students` | student_code, CCCD, thông tin nhân thân, liên hệ, khoa/lớp/khóa | Phiên bản JSONB; chỉ xóa mềm khi không có hợp đồng đang hiệu lực |
| `zones`, `floors`, `rooms` | phân cấp cơ sở vật chất, quy định giới tính, sức chứa, trạng thái | Phiên bản Room; lịch sử kiểm toán khu/tầng; xóa mềm theo ràng buộc |
| `stay_periods` | ngày đầu/cuối kỳ, khả năng đăng ký, biểu giá phòng/nước/điện chung | trạng thái + lịch sử kiểm toán; không có ảnh chụp JSON |
| `electricity_tariffs` | đơn giá cố định hằng tháng có hiệu lực từ một tháng dương lịch | lịch sử giá chỉ ghi thêm + kiểm toán |
| `applications` | trạng thái đơn, sức chứa mong muốn, lý do từ chối | Phiên bản JSONB; không bao giờ xóa mềm |
| `contracts` | trạng thái, ngày hiệu lực, ảnh chụp/trạng thái hiện tại của sinh viên và phòng được phân | Phiên bản JSONB; không bao giờ xóa mềm |
| `room_stays` | khoảng thời gian ở/đặt phòng và lịch sử chuyển phòng | đóng khoảng thời gian bằng sự kiện chỉ ghi thêm + kiểm toán; không xóa cứng hoặc tạo ảnh chụp JSON |
| `invoices` | khoản thu cấp sinh viên hoặc phòng, kỳ, số tiền, hạn thanh toán, trạng thái | Phiên bản JSONB; hủy/sửa, không xóa mềm |
| `meter_readings` | chỉ số đầu/cuối theo phòng/tháng, ảnh chụp đơn giá | chỉ ghi thêm mỗi kỳ hóa đơn; sửa qua sự kiện kiểm toán/điều chỉnh mới |
| `payment_events` | một khoản thanh toán đủ, số tiền và `paid_at`, recorded_by Người quản lý | chỉ ghi thêm; không có trường phương thức; không thanh toán một phần |
| `financial_adjustments` | khoản thu hoặc hoàn tiền hợp đồng/hóa đơn, số tiền, lý do, trạng thái/ngày quyết toán | sổ điều chỉnh chỉ ghi thêm; không thuộc tổng tiền thu |
| `bill_residents` | ảnh chụp người ở có thời gian trùng với hóa đơn phòng/tháng; chỉ dùng để áp dụng hạn chế theo nhóm | ảnh chụp chỉ ghi thêm; không phải nợ cá nhân |
| `registration_restrictions` | sinh viên, hóa đơn phòng nguồn, đang áp dụng/đã gỡ, Người quản lý xác nhận | thay đổi trạng thái/kiểm toán chỉ ghi thêm |
| `incidents`, `incident_events` | trạng thái hiện tại + lịch sử chuyển trạng thái bất biến | không bao giờ xóa mềm |
| `announcements`, `announcement_reads` | thông báo chung trong ứng dụng và dấu đã đọc theo sinh viên | trạng thái (`DRAFT/PUBLISHED/ARCHIVED`) + kiểm toán; giữ dấu đã đọc |
| `entity_versions` | số phiên bản, thực thể/bảng/id, ảnh chụp JSONB, người thực hiện, thời gian, lý do | chỉ ghi thêm cho Sinh viên, Room, Application, Contract, Invoice |
| `audit_events` | hành động, người thực hiện, thực thể, phiên bản trước/sau, chi tiết, thời gian | chỉ ghi thêm, chỉ Quản trị viên được đọc |

### Ràng buộc schema

- Khóa chính UUID cho các thực thể; `student_code` duy nhất; `cccd` duy nhất; email duy nhất không phân biệt hoa thường; mã phòng duy nhất trong tầng; mã tầng duy nhất trong khu. Khóa duy nhất vẫn được giữ cho bản ghi đã xóa mềm.
- Khóa ngoại với `ON DELETE RESTRICT`; mã ứng dụng không bao giờ được xóa cứng thực thể nghiệp vụ. Các bảng liên quan đều có `created_at`, `updated_at` và `version_id NOT NULL` cho bản ghi hiện tại có thể thay đổi.
- Bảng xóa mềm có `is_deleted NOT NULL DEFAULT false`, `deleted_at`, `deleted_by`; kiểm tra deleted_at/deleted_by chỉ được điền khi đã xóa.
- Phòng có `capacity IN (4,6,8)`; số người ở/chỗ đặt <= sức chứa, được bảo đảm trong giao dịch (không thể dùng ràng buộc CHECK đơn giản cho số đếm tổng hợp); chỉ số cuối >= đầu; số tiền hóa đơn >= 0; tháng hóa đơn duy nhất theo phòng và loại hóa đơn.
- Một đơn đang hoạt động mỗi `(student_id, stay_period_id)` nhờ chỉ mục duy nhất từng phần trên các trạng thái PENDING/UNDER_REVIEW/APPROVED. Được đăng ký lại sau REJECTED/CANCELLED.
- Một room_stay hiện tại mỗi hợp đồng đang hiệu lực; cuối khoảng thời gian > đầu; một hóa đơn điện mỗi phòng/tháng; một sự kiện thanh toán mỗi hóa đơn trong MVP.
- Sự kiện điều chỉnh tài chính là các dòng riêng; sự kiện thanh toán vẫn bất biến và tổng thu bảng tổng quan không trừ tiền hoàn.
- Đối tượng trả `invoice` là XOR: hoặc `student_id` cho tiền phòng/nước/phí, hoặc `room_id` cho điện; CHECK cơ sở dữ liệu bảo đảm đúng một đối tượng. Hóa đơn đã trả có `paid_at`; chưa trả có `paid_at` null.
- Đánh chỉ mục khóa ngoại và bộ lọc thường dùng: `student_code`, `email`, `room(zone_id,floor_id,status)`, `application(status,period_id)`, `contract(student_id,status)`, `invoice(status,due_date,period)`, `audit(entity_type,entity_id,created_at)`, tra cứu phiên bản `(entity_type,entity_id,version_no)`.
- Dùng NUMERIC(12,2) cho tiền tệ, kWh số nguyên, dấu thời gian có múi giờ, `DATE` cho ranh giới kỳ; lưu ảnh chụp JSON với phiên bản/khóa schema và tránh bí mật/CCCD trừ khi cần.

## 11. Phiên bản dữ liệu, xóa mềm, kiểm toán, giao dịch

### Bản ghi hiện tại, ảnh chụp và sự kiện kiểm toán

- **Bản ghi hiện tại:** trạng thái vận hành có thể thay đổi, được trả về khi đọc API thông thường.
- **Ảnh chụp lịch sử:** biểu diễn JSONB đầy đủ, an toàn cho nghiệp vụ sau mỗi thay đổi thành công, được đánh số tăng dần theo `(entity_type, entity_id)`; lần tạo đầu là phiên bản 1. Một cập nhật thành công tạo đúng một phiên bản tiếp theo. Khôi phục đọc ảnh chụp cũ nhưng áp dụng như thay đổi/phiên bản mới; không bao giờ ghi lại/xóa phiên bản cũ.
- **Sự kiện kiểm toán:** ai làm gì, khi nào, với bản ghi nào; lý do; phiên bản trước/mới; chi tiết thay đổi cô đọng. Đây là sổ sự kiện, không phải dòng hiện tại và không thay thế ảnh chụp đầy đủ.

### Thuật toán giao dịch trong service

1. Tải dòng hiện tại và kiểm tra quyền/quyền sở hữu cùng các điều kiện tiên quyết nghiệp vụ.
2. Kiểm tra `expected_version`; `version_id_col` của ORM kiểm tra ghi từ phiên bản cũ khi flush.
3. Bắt đầu giao dịch; ghi lại trạng thái trước thay đổi đã chuẩn hóa.
4. Áp dụng thay đổi và tăng `version_id` hiện tại nếu thực thể hỗ trợ phiên bản ảnh chụp.
5. Với năm loại thực thể có phiên bản, thêm dòng `entity_versions` tiếp theo. Với mọi thực thể có thể thay đổi, thêm dòng `audit_events`; bảng sự kiện chỉ ghi thêm lưu các lần chuyển trạng thái.
6. Ghi giao dịch một lần. Bất kỳ lỗi kiểm tra dữ liệu, ràng buộc, phiên bản, ảnh chụp hoặc kiểm toán đều hoàn tác toàn bộ thao tác.
7. Trả về dòng đã cập nhật và `version_id`; xung đột phiên bản cũ được ánh xạ sang HTTP 409 kèm siêu dữ liệu phiên bản hiện tại, không tự động ghi đè.

Cấm cập nhật hàng loạt bỏ qua kiểm tra phiên bản dòng ORM đối với thực thể có phiên bản; thao tác hàng loạt phải đi qua cùng service hoặc dùng SQL compare-and-swap với phiên bản mong đợi tường minh. Tài liệu SQLAlchemy mô tả `version_id_col` phát hiện dữ liệu cũ theo dòng và lưu ý UPDATE/DELETE hàng loạt bỏ qua cơ chế này; quy tắc service tính đến điều đó ([SQLAlchemy version counters](https://docs.sqlalchemy.org/en/20/orm/versioning.html)).

### Quy tắc khôi phục

Chỉ khôi phục bản ghi xóa mềm sau khi vượt qua các kiểm tra mã duy nhất, đối tượng cha đang hoạt động, sức chứa và ràng buộc khóa ngoại. Khôi phục bản ghi và kiểm toán diễn ra trong một giao dịch. Khôi phục phiên bản lịch sử của hợp đồng/hóa đơn phải qua kiểm tra nghiệp vụ; sự kiện tài chính đã thanh toán là bất biến và khôi phục hóa đơn cũ không thể xóa khoản thanh toán. Dùng hủy/điều chỉnh thay vì thay đổi số dư đã thanh toán. Mỗi ảnh chụp được khôi phục trở thành phiên bản mới với lý do `restore from version N`.

## 12. Đặc tả REST API (tóm tắt)

Tiền tố `/api/v1`; JSON; phân trang cursor/page+limit; request id; lỗi thống nhất `{error:{code,message,details}}`; `expected_version` khi cập nhật/khôi phục dữ liệu có thể thay đổi. Xác thực bằng cookie phiên; CSRF cho yêu cầu thay đổi trạng thái; server kiểm tra vai trò và quyền sở hữu.

| Phương thức/đường dẫn | Mục đích | Vai trò |
|---|---|---|
| `POST /auth/register`, `/auth/login`, `POST /auth/logout`, `GET /auth/me` | Vòng đời tài khoản | Công khai/Đã xác thực |
| `GET/PATCH /students/me` | Hồ sơ của Sinh viên; chỉ sửa số điện thoại/địa chỉ | Sinh viên |
| `GET/POST /students`, `GET/PATCH /students/{id}`, `DELETE /students/{id}` | Tìm kiếm/quản lý; DELETE là xóa mềm | Quản trị viên/Người quản lý |
| `GET/POST /zones`, `/zones/{id}`, nested `/floors`, `/rooms` | CRUD/tìm kiếm/thùng rác cơ sở vật chất | Quản trị viên/Người quản lý |
| `GET/POST /periods`, `PATCH /periods/{id}` | Đợt lưu trú, biểu giá, ngày mở | Quản trị viên/Người quản lý |
| `POST /applications`, `GET /applications`, `GET /applications/{id}`, `POST /applications/{id}/review`, `/approve`, `/reject`, `/cancel` | Quy trình đơn đăng ký | Sinh viên/Quản trị viên/Người quản lý theo phạm vi |
| `POST /contracts/{id}/transfers`, `POST /transfers/{id}/approve`, `/reject` | Yêu cầu chuyển phòng | Sinh viên; Quản trị viên/Người quản lý |
| `POST /contracts/{id}/checkout`, `/terminate`, `/confirm-cancel` | Thao tác trả phòng/vi phạm/quá hạn thanh toán | Quản trị viên/Người quản lý; yêu cầu sớm trực tiếp |
| `GET/POST /invoices`, `GET /invoices/{id}`, `POST /invoices/{id}/void`, `/adjust` | Tạo/xem/điều chỉnh hóa đơn | Quản trị viên/Người quản lý; Sinh viên đọc của mình |
| `POST /invoices/{id}/record-payment` | Ghi nhận ngày thanh toán đủ hóa đơn | Chỉ Người quản lý |
| `POST /rooms/{id}/meter-readings`, `GET /electricity-bills` | Điện hằng tháng | Quản trị viên/Người quản lý |
| `GET /incidents`, `POST /incidents`, `POST /incidents/{id}/transition`, `/close` | Vòng đời phản ánh | Sinh viên với phản ánh của mình; Quản trị viên/Người quản lý |
| `GET/POST /announcements`, `POST /announcements/{id}/read` | Thông báo chung trong ứng dụng | Quản trị viên/Người quản lý; Sinh viên đọc |
| `GET /dashboard/summary?from=...&to=...` | Chỉ số tổng hợp; số tiền thu dùng ngày thanh toán trong khoảng | Quản trị viên/Người quản lý |
| `GET /entities/{type}/{id}/versions`, `/versions/{version_no}`, `POST /.../restore` | Lịch sử phiên bản/khôi phục | Quản trị viên/Người quản lý |
| `GET /audit-events` | Truy vấn/lọc kiểm toán bất biến | Chỉ Quản trị viên |
| `GET /trash`, `POST /trash/{type}/{id}/restore` | Xem/khôi phục dữ liệu xóa mềm | Quản trị viên; Người quản lý trong phạm vi nghiệp vụ |

API không bao giờ tin actor_id/vai trò do người dùng cung cấp; người thực hiện lấy từ phiên đã xác thực. Lý do là bắt buộc khi sửa dữ liệu quản trị, từ chối, chấm dứt, xóa/khôi phục, hủy/điều chỉnh và khôi phục phiên bản. Yêu cầu tự phục vụ của Sinh viên có lý do/mô tả rõ ràng khi phù hợp.

### Ánh xạ lỗi

`400` dữ liệu không hợp lệ; `401` không có phiên; `403` vai trò/phạm vi; `404` tài nguyên không tồn tại hoặc bị ẩn; `409` phiên bản cũ, xung đột duy nhất/sức chứa/hợp đồng đang hiệu lực, đơn đang hoạt động trùng lặp; `422` chuyển trạng thái không hợp lệ; `500` lỗi chung kèm request id (không lộ chi tiết SQL cho người dùng).

## 13. Rà soát thiết kế cơ sở dữ liệu

- **PK/FK:** khóa chính UUID; khóa ngoại RESTRICT bảo toàn liên kết lịch sử; không xóa dây chuyền dữ liệu nghiệp vụ.
- **Duy nhất:** email chuẩn hóa, mã sinh viên, CCCD; mã theo phạm vi phân cấp; đơn đang hoạt động duy nhất từng phần; hóa đơn điện phòng/tháng.
- **Kiểm tra:** tập giá trị sức chứa; ngày hợp lệ; số tiền không âm; nhất quán thời điểm thanh toán; đối tượng hóa đơn XOR; chỉ số công tơ không giảm; số phiên bản >= 1.
- **Chỉ mục:** khóa ngoại và bộ lọc thường dùng; chỉ dùng GIN nếu cần truy vấn JSONB (ảnh chụp thường được lấy bằng khóa thực thể/phiên bản, nên mặc định không dùng GIN).
- **JSONB:** ảnh chụp là dữ liệu trạng thái đầy đủ bất biến có `snapshot_schema_version`; các trường hiện tại có thể tìm kiếm vẫn ở dạng quan hệ. Loại bỏ hash mật khẩu, token phiên và bí mật. Che CCCD trong API liệt kê rộng.
- **Số phiên bản:** giao dịch khóa dòng thực thể hiện tại (hoặc bộ đếm nguyên tử theo thực thể) trước khi cấp `max(version_no)+1`; ràng buộc duy nhất `(entity_type, entity_id, version_no)` ngăn trùng số.
- **Phân phòng đồng thời:** khóa/so sánh dòng phòng và số người ở/chỗ đặt trong một giao dịch; điều kiện sức chứa được bảo đảm bằng bộ đếm đặt chỗ nguyên tử hoặc khóa dòng tuần tự, không chỉ bằng kiểm tra đọc rồi ghi. Khóa lạc quan bảo vệ sửa thực thể; phân bổ sức chứa dùng giao dịch/khóa dòng vì đây là bất biến liên quan nhiều dòng.
- **Toàn vẹn tham chiếu:** ảnh chụp lịch sử/tham chiếu kiểm toán là định danh logic không xóa cứng dây chuyền; bảng liên quan tiền và người ở giữ ID ổn định.

### Các kịch bản ví dụ

**Phiên bản và hoàn tác:** Người quản lý đổi sức chứa/trạng thái phòng với expected_version=8. Dịch vụ tạo ảnh chụp v8, cập nhật bản hiện tại thành v9, thêm kiểm toán. Nếu thêm kiểm toán vi phạm ràng buộc cơ sở dữ liệu, giao dịch hoàn tác phòng và phiên bản, giữ v8 hiện tại.
**Khôi phục:** Người quản lý khôi phục thông tin liên hệ/hồ sơ Sinh viên v2. Dịch vụ tải v1, kiểm tra ràng buộc nghiệp vụ hiện tại, áp dụng giá trị thành v3, giữ v1/v2 và ghi nguồn khôi phục vào kiểm toán.
**Khóa lạc quan:** Hai Người quản lý tải phòng v5. A lưu và tạo v6. Lần lưu của B với expected_version=5 trả 409 và không thay đổi ảnh chụp/kiểm toán; B tải lại và xem xét.
**Không vượt sức chứa:** Hai lượt duyệt tranh một chỗ. Khóa dòng/sức chứa phòng tuần tự hóa; lượt đầu tạo đặt chỗ. Lượt thứ hai kiểm tra lại số lượng và phải chọn phòng khác đủ điều kiện hoặc từ chối.
**Nợ điện:** Hóa đơn phòng R tháng 4 ghi nhận cư dân A/B. Nếu quá hạn, cả hai bị hạn chế đăng ký. Thanh toán là một sự kiện cấp phòng; Người quản lý xác nhận gỡ; lịch sử được giữ lại.

## 14. Bảo mật, sao lưu, khôi phục

### Bảo mật

- Server Flask là client cơ sở dữ liệu duy nhất; trình duyệt không nhận URL DB hoặc bí mật dịch vụ Supabase.
- HTTPS, cookie bảo mật, CSRF, danh sách origin CORS cho phép chặt chẽ, RBAC phía server và kiểm tra quyền sở hữu từng bản ghi.
- Lưu mật khẩu bằng hàm băm mật khẩu thích ứng tiêu chuẩn; tránh tự xây dựng mật mã. Không đặt lại mật khẩu trong MVP.
- Kiểm tra và chuẩn hóa email, CCCD, điện thoại, mã, ngày, giá trị tiền và công tơ. Dùng tham số ràng buộc ORM; escape đầu ra trong UI.
- Endpoint nhật ký kiểm toán chỉ cho Quản trị viên; đường ghi chỉ qua service; không có route cập nhật/xóa. Không đưa PII vào chi tiết kiểm toán khi không cần; lưu tên trường và giá trị trước/sau đã che hoặc loại bỏ với dữ liệu nhạy cảm.
- Giữ bí mật trong môi trường/bộ quản lý cấu hình; tách dự án Supabase dev/test/prod; xoay vòng thông tin xác thực demo; dùng vai trò DB có quyền tối thiểu khi được hỗ trợ.

### Đề xuất sao lưu và khôi phục

- Với MVP đại học, xuất bản sao logic bằng Supabase CLI/`pg_dump` trước migration và theo lịch định kỳ; lưu bản mã hóa ngoài dự án cơ sở dữ liệu đang hoạt động; giữ riêng các migration Alembic có phiên bản và bộ dữ liệu seed.
- Nếu dùng gói Supabase có sao lưu hằng ngày được quản lý, kiểm tra thời gian lưu giữ trong bảng điều khiển và khôi phục vào dự án mới/môi trường thử nghiệm trước khi thay thế dự án đang hoạt động. Theo tài liệu hiện tại, sao lưu tự động hằng ngày áp dụng cho Pro/Team/Enterprise; dự án Free nên xuất định kỳ. PITR là tiện ích trả phí. Khôi phục thay thế trạng thái cơ sở dữ liệu và gây gián đoạn; khôi phục vào dự án mới trước giúp giữ trạng thái hiện tại. Xem [Sao lưu cơ sở dữ liệu Supabase](https://supabase.com/docs/guides/platform/backups).
- Bản sao lưu chưa được chứng minh cho đến khi khôi phục: định kỳ khôi phục vào dự án tạm/staging, chạy kiểm tra trạng thái Alembic, kiểm tra số lượng/quan hệ và luồng đăng nhập/báo cáo mẫu, sau đó ghi lại thời gian và các bước khôi phục.
- Mục tiêu khôi phục MVP: đặt thủ công RPO (mất dữ liệu tối đa giữa các lần xuất) là 24 giờ và RTO (thời gian khôi phục) là 1 ngày làm việc; chỉ điều chỉnh nếu nhu cầu triển khai đòi hỏi. PITR/sao chép tự động ngoài cơ sở là chức năng nâng cao.
- Kết nối Postgres bên ngoài Supabase dùng URL trực tiếp hoặc pooler tùy mạng triển khai; backend chạy lâu dài có thể kết nối trực tiếp nếu mạng hỗ trợ, hoặc dùng session pooler trên mạng chỉ có IPv4. Giữ pool SQLAlchemy ở mức vừa phải; migration nên dùng kết nối trực tiếp khi có thể. Xem [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres) và [pooling guidance](https://supabase.com/docs/guides/database/connecting-to-postgres/connection-pooling-and-limits).

## 15. Trường hợp kiểm thử và tiêu chí nghiệm thu (chỉ yêu cầu)

1. Đăng ký tài khoản Sinh viên hợp lệ; vai trò là Sinh viên và tài khoản dùng được ngay. Email/student_code/CCCD trùng bị từ chối.
2. Sinh viên không thể đổi vai trò/CCCD/tên; chỉ được đổi số điện thoại/địa chỉ. Sinh viên không thể lấy dữ liệu của sinh viên khác.
3. Không thể tồn tại hai đơn đang hoạt động cho cùng Sinh viên/đợt; đơn bị từ chối/đã hủy cho phép đăng ký lại.
4. Duyệt chọn phòng cùng giới và đặt chỗ. Có thể phân phòng có sức chứa khác mong muốn. Nếu không có phòng cùng giới, từ chối phải có lý do.
5. Duyệt tạo hợp đồng/hóa đơn/đặt chỗ/ảnh chụp/kiểm toán một cách nguyên tử; lỗi kiểm toán/ảnh chụp được kích hoạt để kiểm thử không để lại thay đổi một phần.
6. Không có biên nhận trước khi thanh toán đủ kỳ đầu; lưu paid_at; quá hạn 7 ngày có thể xử lý; xác nhận sẽ hủy đơn/hợp đồng và giải phóng phòng; không tự động hủy trước khi xác nhận.
7. Yêu cầu chuyển phòng không thể đổi phòng trước khi Người quản lý duyệt; duyệt đổi lượt ở, cập nhật hợp đồng, điều chỉnh phí theo tỷ lệ và cập nhật lịch sử/kiểm toán một cách nguyên tử.
8. Hoàn tiền trả phòng sớm dùng mẫu số từ ngày duyệt đến cuối kỳ; không hoàn tiền nước/phí; ghi chỉ số điện chốt; quản lý xác nhận hoàn tất.
9. Chỉ số điện yêu cầu cuối >= đầu; số tiền hóa đơn bằng chênh lệch × đơn giá cố định; thay đổi giá chỉ có hiệu lực từ tháng sau; một hóa đơn mỗi phòng/tháng.
10. Hạn chế do hóa đơn phòng quá hạn áp dụng cho tất cả người ở trong tháng; chỉ thanh toán hóa đơn chưa gỡ hạn chế cho đến khi Người quản lý xác nhận.
11. Vòng đời phản ánh từ chối chuyển trạng thái không hợp lệ; Sinh viên đóng phản ánh của mình; CLOSED không thể mở lại; có thể gửi phản ánh mới.
12. Sinh viên không thể truy cập phiên bản/kiểm toán; Người quản lý có thể xem/khôi phục phiên bản nhưng không xem kiểm toán; chỉ Quản trị viên đọc kiểm toán; API không thể sửa/xóa kiểm toán.
13. Xóa mềm bị chặn bởi đối tượng con/hợp đồng đang hoạt động; khôi phục thất bại khi trùng mã/đối tượng cha không hoạt động/xung đột sức chứa và giữ nguyên toàn bộ lịch sử.
14. Cập nhật phiên bản cũ trả 409; dòng hiện tại, ảnh chụp, kiểm toán không đổi. Một cập nhật thành công có đúng một phiên bản tiếp theo và một sự kiện kiểm toán.
15. Tổng số trên bảng tổng quan khớp dữ liệu kiểm thử: sinh viên = sinh viên có hợp đồng đang hiệu lực hoặc chỗ đặt; tỷ lệ lấp đầy = số giường đang ở/đặt trước chia sức chứa phòng không bảo trì; phòng trống = phòng còn sức chứa; trạng thái thanh toán = PAID/UNPAID/OVERDUE; tổng thu = các sự kiện thanh toán đủ có `paid_at` trong khoảng ngày đã chọn (tổng tiền, chưa trừ hoàn tiền/điều chỉnh).

## 16. Lộ trình phát triển và nhóm

### 7 giai đoạn

1. **Phân tích và thiết kế hệ thống:** phê duyệt thiết kế này; hoàn thiện ràng buộc; ERD/API; tiêu chí nghiệm thu.
2. **Khởi tạo dự án:** tạo kho GitHub, quy tắc nhánh, khung ứng dụng Flask, cấu hình, DB phát triển Supabase, nền tảng SQLAlchemy/Alembic, migration, dữ liệu seed vai trò.
3. **Phát triển backend:** xác thực/vai trò; cơ sở vật chất/sinh viên; đơn/hợp đồng/phân phòng; hóa đơn; phiên bản/kiểm toán/xóa mềm/khôi phục; API phản ánh/thông báo/bảng tổng quan.
4. **Phát triển frontend:** ứng dụng JavaScript thuần/Bootstrap riêng; màn hình xác thực, bảng tổng quan, bảng dữ liệu/tìm kiếm, biểu mẫu, xét duyệt/phân phòng, hóa đơn, thùng rác/lịch sử phiên bản.
5. **Xử lý và trực quan hóa dữ liệu:** định nghĩa truy vấn tổng hợp; báo cáo Pandas/NumPy; biểu đồ bảng tổng quan Matplotlib; kiểm tra tính toán.
6. **Kiểm thử và QA:** kiểm thử đơn vị/dịch vụ/API/cơ sở dữ liệu; ma trận vai trò; dữ liệu kiểm thử đồng thời, hoàn tác, khôi phục, hóa đơn; danh sách kiểm tra UAT.
7. **Triển khai và tài liệu:** cấu hình bí mật/CORS/HTTPS, kết nối Supabase, migration, hướng dẫn sao lưu/khôi phục, hướng dẫn người dùng, dữ liệu demo, báo cáo cuối.

### Phân công hai thành viên

| Giai đoạn | Sinh viên A – Backend/DB | Sinh viên B – Frontend/QA |
|---|---|---|
| 1 | Rà soát ERD, giao dịch/phiên bản/API | trường hợp sử dụng, wireframe, tiêu chí nghiệm thu |
| 2 | Cấu hình Flask, SQLAlchemy, Alembic, DB phát triển | khung Bootstrap, JS API client, quy ước Git |
| 3 | xác thực, cơ sở vật chất, đăng ký, hóa đơn, phiên bản/kiểm toán | rà soát hợp đồng API, hỗ trợ dữ liệu kiểm thử/nghiệm thu, tích hợp phản ánh/thông báo |
| 4 | ổn định API, bộ tuần tự hóa, xác thực/CORS | trang, biểu mẫu, bảng, kiểm tra dữ liệu, điều hướng theo vai trò |
| 5 | endpoint tính toán/tổng hợp, kiểm tra dữ liệu | biểu đồ, bộ lọc, hiển thị bảng tổng quan |
| 6 | kiểm thử và sửa lỗi DB/service/đồng thời | kịch bản nghiệm thu UI/API, hồi quy, phân loại lỗi |
| 7 | triển khai backend và hướng dẫn sao lưu/khôi phục | hướng dẫn người dùng, ảnh chụp, kịch bản demo, báo cáo |

Cả hai thành viên rà soát PR. Đổi lĩnh vực phụ trách ít nhất một công việc tích hợp để tránh rủi ro chỉ một người nắm giữ.

### Quy trình Git

- `main` chứa công việc đã rà soát/tích hợp; nhánh tính năng ngắn `feat/<module>-<task>`, `fix/<issue>`; một PR cho mỗi đơn vị công việc gắn kết.
- Yêu cầu một đồng đội rà soát; thay đổi migration nêu ảnh hưởng schema và ghi chú hoàn tác; không push trực tiếp vào `main` sau thiết lập ban đầu.
- Merge PR nhỏ thường xuyên; giải quyết xung đột trên nhánh tính năng; chạy kiểm tra nghiệm thu trước khi merge; gắn tag mốc `v0.x` và demo cuối `v1.0.0`.
- Không bao giờ commit `.env`, mật khẩu, dữ liệu CCCD demo hoặc bản dump sản xuất. Dùng dữ liệu kiểm thử tổng hợp.

## 17. Các lựa chọn triển khai dành cho người thực hiện

- Cấu trúc application factory/package Flask cụ thể và quy ước tuần tự hóa endpoint chính xác.
- Chi tiết triển khai cookie/session và cơ chế vô hiệu hóa phiên.
- Gói/môi trường Supabase cụ thể sẵn có; thời gian giữ bản sao lưu và lệnh khôi phục chính xác phụ thuộc vào lựa chọn đó.
- Người quản lý đặt hạn thanh toán hóa đơn hằng tháng; hóa đơn khi duyệt dùng cùng ngưỡng đủ điều kiện hủy 7 ngày.
- Triển khai truy vấn phân phòng theo giới tính: ưu tiên quy định khu trước, sau đó tầng, rồi phòng; phòng luôn phải phù hợp giới tính cư dân. Nếu quy định xung đột, dùng quy định khác null cụ thể nhất để xét điều kiện và giữ thứ bậc làm ưu tiên. Cần kiểm tra cách hiểu này khi rà soát thiết kế.
- Chỉ khôi phục phiên bản hợp đồng/hóa đơn nếu đạt ràng buộc nghiệp vụ; sự kiện tài chính đã thanh toán không bao giờ bị xóa, việc sửa sai dùng sự kiện điều chỉnh/hủy riêng.
- Đề xuất lưu hoàn tiền/chênh lệch chuyển phòng thành các bản ghi điều chỉnh tài chính riêng (thu/hoàn) có lý do và ngày quyết toán; tổng thu gộp trên bảng tổng quan không bao gồm các khoản hoàn chi ra.
- Các trường danh mục phí bổ sung và độ chính xác tiền tệ cụ thể là lựa chọn thiết kế có thể cấu hình; không thêm cổng thanh toán hoặc nền tảng khác.

## 18. Danh sách kiểm tra phê duyệt thiết kế

- [ ] Người dùng phê duyệt kiến trúc, ERD, API, quy tắc phiên bản/xóa mềm/kiểm toán.
- [ ] Người dùng phê duyệt cookie phiên bảo mật + CSRF + danh sách CORS cho phép chặt chẽ làm mẫu xác thực frontend/API riêng.
- [ ] Người dùng phê duyệt cách hiểu phân phòng theo giới tính, hạn chế khôi phục hóa đơn đã thanh toán và sổ điều chỉnh riêng cho hoàn tiền/chênh lệch chuyển phòng.
- [x] Chỉ số bảng tổng quan: sinh viên đang hoạt động/có chỗ đặt; tỷ lệ lấp đầy trên sức chứa không bảo trì; phòng còn sức chứa được tính là khả dụng; thanh toán theo PAID/UNPAID/OVERDUE; tổng thu theo `paid_at` trong khoảng đã chọn.
- [ ] Người dùng phê duyệt đề xuất RPO/RTO sao lưu.
- [ ] Người dùng xác nhận tài liệu sẵn sàng làm cơ sở cho triển khai sau này.

Sản phẩm thiết kế này không bao gồm ứng dụng Flask, mã nguồn Python, cài đặt phụ thuộc, kết nối cơ sở dữ liệu hoặc migration.
