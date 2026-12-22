const labels = {
  STUDENT: "Sinh viên", MANAGER: "Quản lý", ADMIN: "Quản trị viên",
  ZONE: "Khu", FLOOR: "Tầng", ROOM: "Phòng", APPLICATION: "Đơn đăng ký",
  CONTRACT: "Hợp đồng", INVOICE: "Hóa đơn", MALE: "Nam", FEMALE: "Nữ",
  STAY_PERIOD: "Kỳ nội trú", ELECTRICITY_TARIFF: "Đơn giá điện",
  FINANCIAL_ADJUSTMENT: "Điều chỉnh tài chính", REGISTRATION_RESTRICTION: "Hạn chế đăng ký",
  USER_ACCOUNT: "Tài khoản", PAYMENT: "Thanh toán", METER_READING: "Chỉ số điện",
  ROOM_STAY: "Lượt ở", CONTRACT_TRANSFER: "Yêu cầu chuyển phòng", INCIDENT: "Sự cố",
  ANNOUNCEMENT: "Thông báo",
  ACTIVE: "Đang hoạt động", INACTIVE: "Ngừng hoạt động", LOCKED: "Đã khóa",
  AVAILABLE: "Còn chỗ", UNAVAILABLE: "Không khả dụng", FULL: "Đã đầy", MAINTENANCE: "Bảo trì",
  DRAFT: "Bản nháp", OPEN: "Mở đăng ký", CLOSED: "Đã đóng",
  PENDING: "Chờ xử lý", UNDER_REVIEW: "Đang xét duyệt", APPROVED: "Đã duyệt",
  REJECTED: "Đã từ chối", CANCELLED: "Đã hủy", PENDING_PAYMENT: "Chờ thanh toán",
  PENDING_CHECKIN: "Chờ nhận phòng", COMPLETED: "Đã hoàn tất",
  EXPIRED: "Hết hạn", TERMINATED: "Đã chấm dứt", ENDED: "Đã kết thúc",
  RESERVED: "Đã giữ chỗ", OCCUPIED: "Đang ở", VIOLATION: "Vi phạm",
  UNPAID: "Chưa thanh toán", OVERDUE: "Quá hạn", PAID: "Đã thanh toán",
  VOID: "Đã vô hiệu", VOIDED: "Đã vô hiệu", RELEASED: "Đã gỡ",
  ROOM_RENT: "Tiền phòng", RENT: "Tiền phòng", WATER: "Nước", FEE: "Phí", ELECTRICITY: "Điện",
  CHARGE: "Thu thêm", REFUND: "Hoàn tiền", SETTLED: "Đã quyết toán",
  SUBMITTED: "Đã gửi", RECEIVED: "Đã tiếp nhận", IN_PROGRESS: "Đang xử lý",
  RESOLVED: "Đã xử lý", PUBLISHED: "Đã công bố", ARCHIVED: "Đã lưu trữ",
  CREATE: "Tạo", UPDATE: "Cập nhật", SOFT_DELETE: "Xóa mềm", RESTORE: "Khôi phục",
  RESTORE_VERSION: "Khôi phục phiên bản", REGISTER: "Đăng ký", ROLE_CHANGE: "Đổi vai trò",
  REVIEW: "Xét duyệt", REJECT: "Từ chối", CANCEL: "Hủy", APPROVE: "Phê duyệt",
  RESERVE: "Giữ chỗ", TRANSFER_REQUEST: "Yêu cầu chuyển phòng", TRANSFER: "Chuyển phòng",
  APPROVE_TRANSFER: "Duyệt chuyển phòng", REJECT_TRANSFER: "Từ chối chuyển phòng",
  TERMINATE: "Chấm dứt", END: "Kết thúc", CONFIRM_CANCEL: "Xác nhận hủy",
  EARLY_CHECKOUT: "Trả phòng sớm", RECORD_METER: "Ghi chỉ số điện",
  RECORD_PAYMENT: "Ghi nhận thanh toán", ACTIVATE: "Kích hoạt", SETTLE: "Quyết toán",
  RELEASE: "Gỡ hạn chế", TRANSITION: "Chuyển trạng thái", CLOSE: "Đóng",
  PUBLISH: "Công bố", ARCHIVE: "Lưu trữ"
};

export function enumLabel(value) {
  return Object.prototype.hasOwnProperty.call(labels, value) ? labels[value] : value;
}

const fields = {
  email: "Email", password: "Mật khẩu", student_code: "Mã sinh viên", full_name: "Họ và tên",
  cccd: "CCCD", date_of_birth: "Ngày sinh", gender: "Giới tính", phone_number: "Số điện thoại",
  address: "Địa chỉ", faculty: "Khoa", class_name: "Lớp", academic_year: "Khóa học",
  user_id: "Tài khoản", student_id: "Sinh viên", room_id: "Phòng", target_room_id: "Phòng muốn chuyển đến",
  contract_id: "Hợp đồng", stay_period_id: "Kỳ nội trú", desired_capacity: "Sức chứa mong muốn",
  capacity: "Sức chứa", name: "Tên", code: "Mã", status: "Trạng thái", type: "Loại",
  reason: "Lý do", description: "Mô tả", title: "Tiêu đề", body: "Nội dung",
  amount: "Số tiền", due_at: "Hạn thanh toán", paid_at: "Ngày thanh toán",
  starts_on: "Ngày bắt đầu", ends_on: "Ngày kết thúc", period_start: "Ngày bắt đầu",
  period_end: "Ngày kết thúc", effective_on: "Ngày hiệu lực", effective_month: "Tháng hiệu lực",
  room_total_price: "Giá phòng", water_fee_per_student: "Phí nước", unit_price: "Đơn giá",
  start_kwh: "Chỉ số điện đầu", end_kwh: "Chỉ số điện cuối", closing_meter_kwh: "Chỉ số điện cuối",
  expected_version: "Phiên bản", version_no: "Số phiên bản", operational_status: "Trạng thái vận hành",
  termination_type: "Loại chấm dứt", kind: "Loại điều chỉnh", profile: "Hồ sơ"
};

const messages = {
  "Authentication required": "Vui lòng đăng nhập.",
  "Insufficient permissions": "Bạn không có đủ quyền thực hiện thao tác này.",
  "You do not have permission to access this resource": "Bạn không có quyền truy cập dữ liệu này.",
  "Invalid email or password": "Email hoặc mật khẩu không đúng.",
  "Account is inactive or locked": "Tài khoản đã ngừng hoạt động hoặc bị khóa.",
  "An account with this email already exists": "Email này đã được đăng ký.",
  "Valid email is required": "Vui lòng nhập email hợp lệ.",
  "Invalid or missing CSRF token": "Phiên làm việc không hợp lệ. Vui lòng tải lại trang.",
  "Resource conflicts with existing data": "Dữ liệu bị trùng hoặc xung đột với dữ liệu hiện có.",
  "Resource not found": "Không tìm thấy dữ liệu.",
  "Bad request": "Yêu cầu không hợp lệ.",
  "Method not allowed": "Thao tác không được phép.",
  "Unsupported media type": "Định dạng dữ liệu không được hỗ trợ.",
  "Unprocessable entity": "Không thể xử lý dữ liệu đã gửi.",
  "Request could not be processed": "Không thể xử lý yêu cầu.",
  "An unexpected error occurred": "Đã xảy ra lỗi không mong muốn.",
  "Request body must be a JSON object": "Dữ liệu yêu cầu không hợp lệ.",
  "Student already has an active application for this period": "Sinh viên đã có đơn đang xử lý cho kỳ này.",
  "Student has an active registration restriction": "Sinh viên đang bị hạn chế đăng ký.",
  "Stay period is not open for registration": "Kỳ nội trú chưa mở đăng ký.",
  "Stay period is not open for approval": "Kỳ nội trú chưa mở xét duyệt.",
  "Room has no remaining capacity": "Phòng đã hết chỗ.",
  "Room is inactive, deleted, or under maintenance": "Phòng ngừng hoạt động, đã xóa hoặc đang bảo trì.",
  "Room is not eligible for the student's gender": "Phòng không phù hợp với giới tính của sinh viên.",
  "Target room is not eligible for the student's gender": "Phòng muốn chuyển đến không phù hợp với giới tính của sinh viên.",
  "Target room is not active": "Phòng muốn chuyển đến không hoạt động.",
  "A transfer request is already pending": "Đã có yêu cầu chuyển phòng đang chờ xử lý.",
  "Transfer request is no longer pending": "Yêu cầu chuyển phòng không còn ở trạng thái chờ.",
  "Invoice is already paid": "Hóa đơn đã được thanh toán.",
  "Invoice is already void": "Hóa đơn đã bị vô hiệu.",
  "Invoice is not yet overdue": "Hóa đơn chưa quá hạn.",
  "Cannot void a paid invoice": "Không thể vô hiệu hóa hóa đơn đã thanh toán.",
  "Cannot delete a paid invoice": "Không thể xóa hóa đơn đã thanh toán.",
  "Cannot record payment for a void invoice": "Không thể ghi nhận thanh toán cho hóa đơn đã vô hiệu.",
  "Restrictions can only be released after the invoice is paid": "Chỉ có thể gỡ hạn chế sau khi hóa đơn được thanh toán.",
  "Electricity meter reading already exists for this room and month": "Đã có chỉ số điện cho phòng và tháng này.",
  "A tariff already exists for this period and month": "Đã có đơn giá điện cho kỳ và tháng này.",
  "No effective electricity tariff found for this period and month": "Không có đơn giá điện có hiệu lực cho kỳ và tháng này.",
  "Entity is already deleted": "Bản ghi đã bị xóa.",
  "Entity is not deleted": "Bản ghi chưa bị xóa.",
  "Cannot restore entity due to unique key conflict": "Không thể khôi phục vì dữ liệu bị trùng.",
  "Cannot restore entity while parent record is deleted": "Không thể khôi phục khi bản ghi cấp trên đã bị xóa.",
  "Incident is already CLOSED": "Sự cố đã được đóng.",
  "Archived announcements cannot be republished": "Không thể công bố lại thông báo đã lưu trữ.",
  "Administrator cannot change their own role": "Quản trị viên không thể thay đổi vai trò của chính mình.",
  "student_code already exists": "Mã sinh viên đã tồn tại.",
  "cccd already exists": "Số CCCD đã tồn tại.",
  "capacity must be one of 4, 6, or 8": "Sức chứa phải là 4, 6 hoặc 8.",
  "desired_capacity must be one of 4, 6, or 8": "Sức chứa mong muốn phải là 4, 6 hoặc 8.",
  "ends_on must be after starts_on": "Ngày kết thúc phải sau ngày bắt đầu.",
  "period_end must be on or after period_start": "Ngày kết thúc phải từ ngày bắt đầu trở đi.",
  "end_kwh must be greater than or equal to start_kwh": "Chỉ số điện cuối phải lớn hơn hoặc bằng chỉ số đầu.",
  "effective_month must be the first day of a month": "Tháng hiệu lực phải là ngày đầu tháng.",
  "target_room_id must differ from the current room": "Phòng muốn chuyển đến phải khác phòng hiện tại."
};

Object.assign(messages, {
  "Application is no longer approved": "Đơn đăng ký không còn ở trạng thái đã duyệt.",
  "At least one period field is required": "Vui lòng cung cấp ít nhất một thông tin kỳ nội trú.",
  "Cancellation date must be after the reservation start": "Ngày hủy phải sau ngày bắt đầu giữ chỗ.",
  "Cancellation requires at least one unpaid initial invoice": "Chỉ có thể hủy khi còn ít nhất một hóa đơn ban đầu chưa thanh toán.",
  "Cannot add a floor to an inactive zone": "Không thể thêm tầng vào khu ngừng hoạt động.",
  "Cannot add a room to an inactive floor or zone": "Không thể thêm phòng vào tầng hoặc khu ngừng hoạt động.",
  "Cannot approve an application on or after the period end": "Không thể duyệt đơn từ ngày kết thúc kỳ nội trú.",
  "Cannot change a contract's end date through restore": "Không thể đổi ngày kết thúc hợp đồng bằng cách khôi phục.",
  "Cannot change a transaction's lifecycle state through restore": "Không thể đổi trạng thái giao dịch bằng cách khôi phục.",
  "Cannot change period rates after invoices have been issued": "Không thể đổi mức phí của kỳ sau khi đã lập hóa đơn.",
  "Cannot change the amount of a paid invoice through restore": "Không thể đổi số tiền hóa đơn đã thanh toán bằng cách khôi phục.",
  "Cannot restore a paid invoice to an unpaid or void state": "Không thể khôi phục hóa đơn đã thanh toán về trạng thái chưa thanh toán hoặc vô hiệu.",
  "Cannot restore a room above its current capacity": "Không thể khôi phục phòng khi số người vượt sức chứa hiện tại.",
  "Cannot restrict residents for a paid invoice": "Không thể hạn chế đăng ký vì hóa đơn đã thanh toán.",
  "Cannot restrict residents for a void invoice": "Không thể hạn chế đăng ký vì hóa đơn đã vô hiệu.",
  "Cannot transfer on or after the stay period end": "Không thể chuyển phòng từ ngày kết thúc kỳ nội trú.",
  "Checkout date cannot be in the future": "Ngày trả phòng không được ở tương lai.",
  "Checkout date cannot precede the contract start": "Ngày trả phòng không được trước ngày bắt đầu hợp đồng.",
  "Checkout date must be after the active stay start": "Ngày trả phòng phải sau ngày bắt đầu lượt ở hiện tại.",
  "Closing meter cannot be lower than the latest meter reading": "Chỉ số điện cuối không được thấp hơn chỉ số gần nhất.",
  "Contract has an invalid stay-period duration": "Thời gian kỳ nội trú của hợp đồng không hợp lệ.",
  "Contract has no matching active room assignment": "Hợp đồng không có phân phòng đang hiệu lực phù hợp.",
  "Contract has no occupied room assignment": "Hợp đồng không có phòng đang ở.",
  "Contract has no reservation to release": "Hợp đồng không có chỗ giữ cần giải phóng.",
  "Contract no longer matches the transfer request": "Hợp đồng không còn khớp với yêu cầu chuyển phòng.",
  "Electricity invoices must belong to a room": "Hóa đơn tiền điện phải gắn với một phòng.",
  "Exactly one of student_id or room_id must be provided": "Vui lòng chọn sinh viên hoặc phòng, không chọn cả hai.",
  "Expired contracts can only end on or after the period end": "Hợp đồng hết hạn chỉ được kết thúc từ ngày cuối kỳ.",
  "Financial adjustment is already settled": "Khoản điều chỉnh đã được quyết toán.",
  "Floor code already exists in this zone": "Mã tầng đã tồn tại trong khu này.",
  "Gender designation conflicts with current room residents": "Giới tính chỉ định không phù hợp với người đang ở.",
  "Incident is CLOSED and terminal; cannot reopen": "Sự cố đã đóng và không thể mở lại.",
  "Invalid stay-period status transition": "Không thể chuyển kỳ nội trú sang trạng thái này.",
  "Invoice amount must be positive to record payment": "Số tiền hóa đơn phải lớn hơn 0 để ghi nhận thanh toán.",
  "Invoice is not linked to a contract for adjustment": "Hóa đơn không gắn với hợp đồng để điều chỉnh.",
  "New electricity tariffs must take effect next month or later": "Đơn giá điện mới phải có hiệu lực từ tháng sau trở đi.",
  "Non-electricity invoices must belong to a student": "Hóa đơn không phải tiền điện phải gắn với sinh viên.",
  "Only active contracts can be checked out": "Chỉ hợp đồng đang hiệu lực mới được trả phòng.",
  "Only active contracts can be terminated": "Chỉ hợp đồng đang hiệu lực mới được chấm dứt.",
  "Only active contracts can request a transfer": "Chỉ hợp đồng đang hiệu lực mới được yêu cầu chuyển phòng.",
  "Only electricity invoices trigger room registration restrictions": "Chỉ hóa đơn tiền điện mới áp dụng hạn chế đăng ký theo phòng.",
  "Only in-review applications can be approved": "Chỉ đơn đang xét duyệt mới được duyệt.",
  "Only pending applications can enter review": "Chỉ đơn đang chờ mới được đưa vào xét duyệt.",
  "Only pending or in-review applications can be rejected": "Chỉ đơn đang chờ hoặc đang xét duyệt mới được từ chối.",
  "Only pending-payment contracts can be cancelled": "Chỉ hợp đồng chờ thanh toán mới được hủy.",
  "Only pre-approval applications can be cancelled": "Chỉ đơn chưa được duyệt mới được hủy.",
  "Payment event already exists for this invoice": "Đã có ghi nhận thanh toán cho hóa đơn này.",
  "Period dates cannot change after the period opens": "Không thể đổi ngày của kỳ sau khi mở đăng ký.",
  "Room allocation is available only before approval": "Chỉ có thể phân phòng trước khi duyệt đơn.",
  "Room and water rates are fixed after the period opens": "Giá phòng và phí nước không thể thay đổi sau khi kỳ mở.",
  "Room capacity cannot be below current occupancy": "Sức chứa phòng không được thấp hơn số người đang ở.",
  "Room code already exists on this floor": "Mã phòng đã tồn tại trên tầng này.",
  "Room contains residents of another gender": "Phòng có người ở thuộc giới tính khác.",
  "Stay period has not ended": "Kỳ nội trú chưa kết thúc.",
  "Termination date must be after the active stay start": "Ngày chấm dứt phải sau ngày bắt đầu lượt ở hiện tại.",
  "Transfer effective date must follow the current stay start": "Ngày chuyển phòng phải sau ngày bắt đầu lượt ở hiện tại.",
  "Unpaid cancellation is actionable only after seven days": "Chỉ có thể xác nhận hủy chưa thanh toán sau bảy ngày.",
  "Use contract termination to confirm checkout at period end": "Hãy chấm dứt hợp đồng để xác nhận trả phòng vào cuối kỳ.",
  "Violation effective date must be current or before the period end": "Ngày hiệu lực vi phạm phải phù hợp với ngày hiện tại hoặc trước khi kết thúc kỳ.",
  "You do not have permission to close this incident": "Bạn không có quyền đóng sự cố này.",
  "You do not have permission to view this incident": "Bạn không có quyền xem sự cố này.",
  "Zone code already exists": "Mã khu đã tồn tại.",
  "student_code, full_name, and cccd are required": "Vui lòng nhập mã sinh viên, họ tên và CCCD.",
  "from must be on or before to": "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.",
  "page and page_size must be integers": "Số trang và kích thước trang phải là số nguyên.",
  "page must be positive and page_size must be between 1 and 100": "Số trang phải lớn hơn 0 và kích thước trang phải từ 1 đến 100.",
  "reason is required for facility changes": "Vui lòng nhập lý do thay đổi cơ sở vật chất.",
  "reason is required for period changes": "Vui lòng nhập lý do thay đổi kỳ nội trú.",
  "expected_version is required for versioned entities": "Thiếu phiên bản dữ liệu. Vui lòng tải lại trang."
});

export function errorLabel(error) {
  const message = error?.message || "";
  if (messages[message]) return messages[message];
  if (/Expected version .*current version/.test(message)) return "Dữ liệu đã thay đổi so với phiên bản đang xem.";
  const notFound = {
    Student: "sinh viên", "Student profile": "hồ sơ sinh viên", User: "tài khoản",
    Application: "đơn đăng ký", Contract: "hợp đồng", Invoice: "hóa đơn",
    Room: "phòng", "Target room": "phòng muốn chuyển đến", Floor: "tầng", Zone: "khu",
    "Stay period": "kỳ nội trú", Incident: "sự cố", Announcement: "thông báo",
    "Transfer request": "yêu cầu chuyển phòng", "Version snapshot": "phiên bản",
    "Current room": "phòng hiện tại", "Room hierarchy": "thông tin khu, tầng, phòng",
    "Financial adjustment": "khoản điều chỉnh tài chính", "Published announcement": "thông báo đã công bố"
  };
  for (const [name, label] of Object.entries(notFound)) {
    if (message === `${name} not found`) return `Không tìm thấy ${label}.`;
  }
  const passwordMin = message.match(/^Password must be at least (\d+) characters long$/);
  if (passwordMin) return `Mật khẩu phải có ít nhất ${passwordMin[1]} ký tự.`;
  const passwordMax = message.match(/^Password must not exceed (\d+) characters$/);
  if (passwordMax) return `Mật khẩu không được quá ${passwordMax[1]} ký tự.`;
  const match = message.match(/^([a-z_]+) (is required|must be a string|must be an integer|must be positive|cannot be negative|must be a valid UUID|must be an ISO date|must be an ISO datetime|must be a decimal number|must be a non-negative amount)$/);
  if (match) {
    const field = fields[match[1]] || "Trường dữ liệu";
    const rules = {
      "is required": "là bắt buộc", "must be a string": "phải là văn bản",
      "must be an integer": "phải là số nguyên", "must be positive": "phải lớn hơn 0",
      "cannot be negative": "không được âm", "must be a valid UUID": "không hợp lệ",
      "must be an ISO date": "phải là ngày hợp lệ", "must be an ISO datetime": "phải là ngày giờ hợp lệ",
      "must be a decimal number": "phải là số", "must be a non-negative amount": "không được âm"
    };
    return `${field} ${rules[match[2]]}.`;
  }
  if (!/[a-zA-Z]/.test(message) || /[ăâđêôơưàáảãạèéẻẽẹìíỉĩịòóỏõọùúủũụỳýỷỹỵ]/i.test(message)) return message;
  console.error("Chi tiết lỗi chưa có bản dịch:", error);
  if (error?.status === 400 || error?.code === "validation_error") return "Dữ liệu chưa hợp lệ. Vui lòng kiểm tra thông tin đã nhập.";
  if (error?.status === 409) return "Không thể thực hiện do dữ liệu hoặc trạng thái hiện tại không phù hợp.";
  if (error?.status === 404) return "Không tìm thấy dữ liệu yêu cầu.";
  return "Không thể hoàn tất yêu cầu. Vui lòng thử lại.";
}
