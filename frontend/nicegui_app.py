from __future__ import annotations

import json
import os
import re
import secrets
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request

from nicegui import app, context, ui
from nicegui.translations import translations

if __package__:
    from .nicegui_admin_pages import register_admin_pages
else:
    from nicegui_admin_pages import register_admin_pages


API_BASE = os.getenv("DORMITORY_API_BASE", "http://127.0.0.1:5000/api/v1")
api_sessions: dict[str, "ApiClient"] = {}

# NiceGUI chưa cung cấp bản dịch tiếng Việt cho các thông báo kết nối.
translations.setdefault("vi", {
    "connection_lost": "Đã mất kết nối.",
    "trying_to_reconnect": "Đang thử kết nối lại...",
    "message_too_long": "Thông điệp quá dài",
    "message_too_long_body": "Thông điệp quá lớn để truyền qua WebSocket.",
})

DISPLAY_VALUES = {
    "ACTIVE": "Đang hoạt động", "INACTIVE": "Ngừng hoạt động", "LOCKED": "Đã khóa",
    "MALE": "Nam", "FEMALE": "Nữ",
    "PENDING": "Chờ xử lý", "UNDER_REVIEW": "Đang xét duyệt",
    "APPROVED": "Đã duyệt", "REJECTED": "Đã từ chối", "CANCELLED": "Đã hủy",
    "PENDING_PAYMENT": "Chờ thanh toán", "EXPIRED": "Hết hạn",
    "TERMINATED": "Đã kết thúc", "COMPLETED": "Đã hoàn thành",
    "DRAFT": "Bản nháp", "OPEN": "Đang mở", "CLOSED": "Đã đóng",
    "SUBMITTED": "Đã gửi", "RECEIVED": "Đã tiếp nhận",
    "IN_PROGRESS": "Đang xử lý", "RESOLVED": "Đã xử lý",
    "PUBLISHED": "Đã công bố", "ARCHIVED": "Đã lưu trữ",
    "UNPAID": "Chưa thanh toán", "PAID": "Đã thanh toán",
    "OVERDUE": "Quá hạn", "VOID": "Đã vô hiệu",
    "ROOM_RENT": "Tiền phòng", "WATER": "Nước", "FEE": "Phí",
    "ELECTRICITY": "Điện", "CHARGE": "Thu thêm", "REFUND": "Hoàn tiền",
    "MAINTENANCE": "Bảo trì", "AVAILABLE": "Còn chỗ", "FULL": "Đã đầy",
    "UNAVAILABLE": "Không khả dụng",
    "RESERVED": "Đã giữ chỗ", "OCCUPIED": "Đang ở", "ENDED": "Đã kết thúc",
    "SETTLED": "Đã quyết toán", "RELEASED": "Đã gỡ hạn chế",
    "STUDENT": "Sinh viên", "ZONE": "Khu", "FLOOR": "Tầng",
    "ROOM": "Phòng", "APPLICATION": "Đơn đăng ký", "CONTRACT": "Hợp đồng",
    "INVOICE": "Hóa đơn", "CREATE": "Tạo mới", "UPDATE": "Cập nhật",
    "DELETE": "Xóa", "SOFT_DELETE": "Xóa mềm", "RESTORE": "Khôi phục",
    "STAY_PERIOD": "Kỳ nội trú", "ELECTRICITY_TARIFF": "Đơn giá điện",
    "FINANCIAL_ADJUSTMENT": "Điều chỉnh tài chính", "USER_ACCOUNT": "Tài khoản",
    "REGISTRATION_RESTRICTION": "Hạn chế đăng ký", "PAYMENT": "Thanh toán",
    "METER_READING": "Chỉ số điện", "ROOM_STAY": "Lượt ở",
    "CONTRACT_TRANSFER": "Yêu cầu chuyển phòng", "INCIDENT": "Sự cố",
    "ANNOUNCEMENT": "Thông báo", "RESTORE_VERSION": "Khôi phục phiên bản",
    "REGISTER": "Đăng ký", "ROLE_CHANGE": "Đổi vai trò", "REVIEW": "Xét duyệt",
    "REJECT": "Từ chối", "CANCEL": "Hủy", "APPROVE": "Phê duyệt",
    "RESERVE": "Giữ chỗ", "TRANSFER_REQUEST": "Yêu cầu chuyển phòng",
    "TRANSFER": "Chuyển phòng", "APPROVE_TRANSFER": "Duyệt chuyển phòng",
    "REJECT_TRANSFER": "Từ chối chuyển phòng", "TERMINATE": "Chấm dứt",
    "END": "Kết thúc", "CONFIRM_CANCEL": "Xác nhận hủy",
    "EARLY_CHECKOUT": "Trả phòng sớm", "RECORD_METER": "Ghi chỉ số điện",
    "RECORD_PAYMENT": "Ghi nhận thanh toán", "ACTIVATE": "Kích hoạt",
    "SETTLE": "Quyết toán", "RELEASE": "Gỡ hạn chế", "TRANSITION": "Chuyển trạng thái",
    "CLOSE": "Đóng", "PUBLISH": "Công bố", "ARCHIVE": "Lưu trữ",
}

API_MESSAGES = {
    "Invalid email or password": "Email hoặc mật khẩu không đúng.",
    "Account is inactive or locked": "Tài khoản đã ngừng hoạt động hoặc bị khóa.",
    "An account with this email already exists": "Email này đã được đăng ký.",
    "Valid email is required": "Vui lòng nhập email hợp lệ.",
    "Authentication required": "Vui lòng đăng nhập để tiếp tục.",
    "Insufficient permissions": "Bạn không có quyền thực hiện thao tác này.",
    "You do not have permission to access this resource": "Bạn không có quyền truy cập nội dung này.",
    "Resource conflicts with existing data": "Dữ liệu bị trùng hoặc xung đột với dữ liệu hiện có.",
    "An unexpected error occurred": "Đã xảy ra lỗi ngoài dự kiến.",
    "Password must be a string": "Mật khẩu phải là chuỗi ký tự.",
    "Password must be at least 8 characters long": "Mật khẩu phải có ít nhất 8 ký tự.",
    "Password must not exceed 128 characters": "Mật khẩu không được vượt quá 128 ký tự.",
    "student_code, full_name, and cccd are required": "Vui lòng nhập mã sinh viên, họ tên và căn cước công dân.",
    "student_code already exists": "Mã sinh viên đã tồn tại.",
    "cccd already exists": "Số căn cước công dân đã tồn tại.",
    "Student not found": "Không tìm thấy sinh viên.",
    "Student profile not found": "Không tìm thấy hồ sơ sinh viên.",
    "Invalid or missing CSRF token": "Phiên làm việc không hợp lệ. Vui lòng tải lại trang.",
    "Request body must be a JSON object": "Dữ liệu yêu cầu không hợp lệ.",
    "Resource not found": "Không tìm thấy dữ liệu.",
    "Bad request": "Yêu cầu không hợp lệ.",
    "Method not allowed": "Thao tác không được phép.",
    "Unsupported media type": "Định dạng dữ liệu không được hỗ trợ.",
    "Unprocessable entity": "Không thể xử lý dữ liệu đã gửi.",
    "Request could not be processed": "Không thể xử lý yêu cầu.",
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
    "Entity is already deleted": "Bản ghi đã bị xóa.",
    "Entity is not deleted": "Bản ghi chưa bị xóa.",
    "Zone code already exists": "Mã khu đã tồn tại.",
    "Floor code already exists in this zone": "Mã tầng đã tồn tại trong khu này.",
    "Room code already exists on this floor": "Mã phòng đã tồn tại trên tầng này.",
    "Only active contracts can be checked out": "Chỉ hợp đồng đang hiệu lực mới được trả phòng.",
    "Only active contracts can be terminated": "Chỉ hợp đồng đang hiệu lực mới được chấm dứt.",
    "Only active contracts can request a transfer": "Chỉ hợp đồng đang hiệu lực mới được yêu cầu chuyển phòng.",
    "Only in-review applications can be approved": "Chỉ đơn đang xét duyệt mới được duyệt.",
    "Only pending applications can enter review": "Chỉ đơn đang chờ mới được đưa vào xét duyệt.",
    "Only pending or in-review applications can be rejected": "Chỉ đơn đang chờ hoặc đang xét duyệt mới được từ chối.",
    "Only pending-payment contracts can be cancelled": "Chỉ hợp đồng chờ thanh toán mới được hủy.",
    "Only pre-approval applications can be cancelled": "Chỉ đơn chưa được duyệt mới được hủy.",
    "Period dates cannot change after the period opens": "Không thể đổi ngày của kỳ sau khi mở đăng ký.",
    "Room capacity cannot be below current occupancy": "Sức chứa phòng không được thấp hơn số người đang ở.",
    "Room contains residents of another gender": "Phòng có người ở thuộc giới tính khác.",
    "Cannot add a floor to an inactive zone": "Không thể thêm tầng vào khu ngừng hoạt động.",
    "Cannot add a room to an inactive floor or zone": "Không thể thêm phòng vào tầng hoặc khu ngừng hoạt động.",
    "Cannot transfer on or after the stay period end": "Không thể chuyển phòng từ ngày kết thúc kỳ nội trú.",
    "Checkout date cannot be in the future": "Ngày trả phòng không được ở tương lai.",
    "Checkout date cannot precede the contract start": "Ngày trả phòng không được trước ngày bắt đầu hợp đồng.",
    "Financial adjustment is already settled": "Khoản điều chỉnh đã được quyết toán.",
    "Payment event already exists for this invoice": "Đã có ghi nhận thanh toán cho hóa đơn này.",
    "capacity must be one of 4, 6, or 8": "Sức chứa phải là 4, 6 hoặc 8.",
    "desired_capacity must be one of 4, 6, or 8": "Sức chứa mong muốn phải là 4, 6 hoặc 8.",
    "ends_on must be after starts_on": "Ngày kết thúc phải sau ngày bắt đầu.",
    "period_end must be on or after period_start": "Ngày kết thúc phải từ ngày bắt đầu trở đi.",
    "end_kwh must be greater than or equal to start_kwh": "Chỉ số điện cuối phải lớn hơn hoặc bằng chỉ số đầu.",
    "effective_month must be the first day of a month": "Tháng hiệu lực phải là ngày đầu tháng.",
    "target_room_id must differ from the current room": "Phòng muốn chuyển đến phải khác phòng hiện tại.",
    "expected_version is required for versioned entities": "Thiếu phiên bản dữ liệu. Vui lòng tải lại trang.",
    "Application is no longer approved": "Đơn đăng ký không còn ở trạng thái đã duyệt.",
    "At least one period field is required": "Vui lòng cung cấp ít nhất một thông tin kỳ nội trú.",
    "Cancellation date must be after the reservation start": "Ngày hủy phải sau ngày bắt đầu giữ chỗ.",
    "Cancellation requires at least one unpaid initial invoice": "Chỉ có thể hủy khi còn ít nhất một hóa đơn ban đầu chưa thanh toán.",
    "Cannot approve an application on or after the period end": "Không thể duyệt đơn từ ngày kết thúc kỳ nội trú.",
    "Cannot change a contract's end date through restore": "Không thể đổi ngày kết thúc hợp đồng bằng cách khôi phục.",
    "Cannot change a transaction's lifecycle state through restore": "Không thể đổi trạng thái giao dịch bằng cách khôi phục.",
    "Cannot change period rates after invoices have been issued": "Không thể đổi mức phí của kỳ sau khi đã lập hóa đơn.",
    "Cannot change the amount of a paid invoice through restore": "Không thể đổi số tiền hóa đơn đã thanh toán bằng cách khôi phục.",
    "Cannot restore a paid invoice to an unpaid or void state": "Không thể khôi phục hóa đơn đã thanh toán về trạng thái chưa thanh toán hoặc vô hiệu.",
    "Cannot restore a room above its current capacity": "Không thể khôi phục phòng khi số người vượt sức chứa hiện tại.",
    "Cannot restore entity due to unique key conflict": "Không thể khôi phục vì dữ liệu bị trùng.",
    "Cannot restore entity while parent record is deleted": "Không thể khôi phục khi bản ghi cấp trên đã bị xóa.",
    "Cannot restrict residents for a paid invoice": "Không thể hạn chế đăng ký vì hóa đơn đã thanh toán.",
    "Cannot restrict residents for a void invoice": "Không thể hạn chế đăng ký vì hóa đơn đã vô hiệu.",
    "Cannot record payment for a void invoice": "Không thể ghi nhận thanh toán cho hóa đơn đã vô hiệu.",
    "Checkout date must be after the active stay start": "Ngày trả phòng phải sau ngày bắt đầu lượt ở hiện tại.",
    "Closing meter cannot be lower than the latest meter reading": "Chỉ số điện cuối không được thấp hơn chỉ số gần nhất.",
    "Contract has an invalid stay-period duration": "Thời gian kỳ nội trú của hợp đồng không hợp lệ.",
    "Contract has no matching active room assignment": "Hợp đồng không có phân phòng đang hiệu lực phù hợp.",
    "Contract has no occupied room assignment": "Hợp đồng không có phòng đang ở.",
    "Contract has no reservation to release": "Hợp đồng không có chỗ giữ cần giải phóng.",
    "Contract no longer matches the transfer request": "Hợp đồng không còn khớp với yêu cầu chuyển phòng.",
    "Electricity invoices must belong to a room": "Hóa đơn tiền điện phải gắn với một phòng.",
    "Electricity meter reading already exists for this room and month": "Đã có chỉ số điện cho phòng và tháng này.",
    "Exactly one of student_id or room_id must be provided": "Vui lòng chọn sinh viên hoặc phòng, không chọn cả hai.",
    "Expired contracts can only end on or after the period end": "Hợp đồng hết hạn chỉ được kết thúc từ ngày cuối kỳ.",
    "Gender designation conflicts with current room residents": "Giới tính chỉ định không phù hợp với người đang ở.",
    "Incident is already CLOSED": "Sự cố đã được đóng.",
    "Incident is CLOSED and terminal; cannot reopen": "Sự cố đã đóng và không thể mở lại.",
    "Invalid stay-period status transition": "Không thể chuyển kỳ nội trú sang trạng thái này.",
    "Invoice amount must be positive to record payment": "Số tiền hóa đơn phải lớn hơn 0 để ghi nhận thanh toán.",
    "Invoice is not linked to a contract for adjustment": "Hóa đơn không gắn với hợp đồng để điều chỉnh.",
    "New electricity tariffs must take effect next month or later": "Đơn giá điện mới phải có hiệu lực từ tháng sau trở đi.",
    "No effective electricity tariff found for this period and month": "Không có đơn giá điện có hiệu lực cho kỳ và tháng này.",
    "Non-electricity invoices must belong to a student": "Hóa đơn không phải tiền điện phải gắn với sinh viên.",
    "Only electricity invoices trigger room registration restrictions": "Chỉ hóa đơn tiền điện mới áp dụng hạn chế đăng ký theo phòng.",
    "Restrictions can only be released after the invoice is paid": "Chỉ có thể gỡ hạn chế sau khi hóa đơn được thanh toán.",
    "Room allocation is available only before approval": "Chỉ có thể phân phòng trước khi duyệt đơn.",
    "Room and water rates are fixed after the period opens": "Giá phòng và phí nước không thể thay đổi sau khi kỳ mở.",
    "Stay period has not ended": "Kỳ nội trú chưa kết thúc.",
    "Termination date must be after the active stay start": "Ngày chấm dứt phải sau ngày bắt đầu lượt ở hiện tại.",
    "Transfer effective date must follow the current stay start": "Ngày chuyển phòng phải sau ngày bắt đầu lượt ở hiện tại.",
    "Unpaid cancellation is actionable only after seven days": "Chỉ có thể xác nhận hủy chưa thanh toán sau bảy ngày.",
    "Use contract termination to confirm checkout at period end": "Hãy chấm dứt hợp đồng để xác nhận trả phòng vào cuối kỳ.",
    "Violation effective date must be current or before the period end": "Ngày hiệu lực vi phạm phải phù hợp với ngày hiện tại hoặc trước khi kết thúc kỳ.",
    "You do not have permission to close this incident": "Bạn không có quyền đóng sự cố này.",
    "You do not have permission to view this incident": "Bạn không có quyền xem sự cố này.",
    "Archived announcements cannot be republished": "Không thể công bố lại thông báo đã lưu trữ.",
    "Administrator cannot change their own role": "Quản trị viên không thể thay đổi vai trò của chính mình.",
    "A tariff already exists for this period and month": "Đã có đơn giá điện cho kỳ và tháng này.",
    "from must be on or before to": "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.",
    "page and page_size must be integers": "Số trang và kích thước trang phải là số nguyên.",
    "page must be positive and page_size must be between 1 and 100": "Số trang phải lớn hơn 0 và kích thước trang phải từ 1 đến 100.",
    "reason is required for facility changes": "Vui lòng nhập lý do thay đổi cơ sở vật chất.",
    "reason is required for period changes": "Vui lòng nhập lý do thay đổi kỳ nội trú.",
    "sort_order must be 'asc' or 'desc'": "Thứ tự sắp xếp phải là 'asc' hoặc 'desc'.",
    "kind must be CHARGE or REFUND": "Loại điều chỉnh phải là thu thêm hoặc hoàn tiền.",
    "termination_type must be EXPIRED or VIOLATION": "Loại chấm dứt phải là hết hạn hoặc vi phạm.",
    "status must be ACTIVE or INACTIVE": "Trạng thái phải là hoạt động hoặc ngừng hoạt động.",
    "status must be DRAFT, OPEN, or CLOSED": "Trạng thái phải là bản nháp, đang mở hoặc đã đóng.",
    "operational_status must be ACTIVE, MAINTENANCE, or INACTIVE": "Trạng thái vận hành phải là hoạt động, bảo trì hoặc ngừng hoạt động.",
    "Unsupported application status": "Trạng thái đơn đăng ký không được hỗ trợ.",
    "Unsupported contract status": "Trạng thái hợp đồng không được hỗ trợ.",
    "Unsupported transfer status": "Trạng thái chuyển phòng không được hỗ trợ.",
    "Invalid user_id format": "Định dạng mã tài khoản không hợp lệ.",
    "Email must be a string": "Email phải là chuỗi ký tự.",
    "Role must be a string": "Vai trò phải là chuỗi ký tự.",
    "name must be a non-empty string of at most 100 characters": "Tên không được để trống và không được vượt quá 100 ký tự.",
    "due_at must be an ISO datetime with timezone": "Hạn thanh toán phải là ngày giờ ISO có múi giờ.",
    "Version conflict: resource was modified by another request": "Dữ liệu đã được thay đổi bởi một yêu cầu khác.",
}

FIELD_LABELS = {
    "email": "Email", "password": "Mật khẩu", "student_code": "Mã sinh viên",
    "full_name": "Họ và tên", "cccd": "Căn cước công dân", "date_of_birth": "Ngày sinh",
    "gender": "Giới tính", "phone_number": "Số điện thoại", "address": "Địa chỉ",
    "faculty": "Khoa", "class_name": "Lớp", "academic_year": "Khóa học",
    "reason": "Lý do", "amount": "Số tiền", "name": "Tên", "title": "Tiêu đề",
    "body": "Nội dung", "description": "Mô tả", "due_at": "Hạn thanh toán",
    "user_id": "Tài khoản", "student_id": "Sinh viên", "room_id": "Phòng",
    "target_room_id": "Phòng muốn chuyển đến", "contract_id": "Hợp đồng",
    "stay_period_id": "Kỳ nội trú", "desired_capacity": "Sức chứa mong muốn",
    "capacity": "Sức chứa", "starts_on": "Ngày bắt đầu", "ends_on": "Ngày kết thúc",
    "period_start": "Ngày bắt đầu", "period_end": "Ngày kết thúc",
    "paid_at": "Ngày thanh toán", "effective_on": "Ngày hiệu lực",
    "effective_month": "Tháng hiệu lực", "unit_price": "Đơn giá",
    "start_kwh": "Chỉ số điện đầu", "end_kwh": "Chỉ số điện cuối",
    "expected_version": "Phiên bản", "version_no": "Số phiên bản",
    "code": "Mã", "status": "Trạng thái", "type": "Loại", "kind": "Loại điều chỉnh",
    "profile": "Hồ sơ", "operational_status": "Trạng thái vận hành",
    "termination_type": "Loại chấm dứt", "room_total_price": "Giá phòng",
    "water_fee_per_student": "Phí nước mỗi sinh viên", "closing_meter_kwh": "Chỉ số điện cuối",
    "max_capacity": "Sức chứa tối đa", "page": "Số trang", "page_size": "Kích thước trang",
    "from": "Ngày bắt đầu", "to": "Ngày kết thúc",
    "entity_id": "Mã đối tượng", "application_expected_version": "Phiên bản đơn đăng ký",
    "gender_designation": "Giới tính chỉ định", "rejection_reason": "Lý do từ chối",
}

NOT_FOUND_LABELS = {
    "User": "tài khoản", "Application": "đơn đăng ký", "Contract": "hợp đồng",
    "Invoice": "hóa đơn", "Room": "phòng", "Target room": "phòng muốn chuyển đến",
    "Current room": "phòng hiện tại", "Floor": "tầng", "Zone": "khu",
    "Stay period": "kỳ nội trú", "Incident": "sự cố", "Announcement": "thông báo",
    "Published announcement": "thông báo đã công bố", "Transfer request": "yêu cầu chuyển phòng",
    "Version snapshot": "phiên bản", "Room hierarchy": "thông tin khu, tầng, phòng",
    "Financial adjustment": "khoản điều chỉnh tài chính",
    "STUDENT": "sinh viên", "ROOM": "phòng", "APPLICATION": "đơn đăng ký",
    "CONTRACT": "hợp đồng", "INVOICE": "hóa đơn",
}


def api_message(message: str) -> str:
    if message in API_MESSAGES:
        return API_MESSAGES[message]
    integer_error = re.fullmatch(r"invalid literal for int\(\) with base (\d+): (.+)", message)
    if integer_error:
        return f"Không thể chuyển {integer_error.group(2)} thành số nguyên (cơ số {integer_error.group(1)})."
    float_error = re.fullmatch(r"could not convert string to float: (.+)", message)
    if float_error:
        return f"Không thể chuyển {float_error.group(1)} thành số thực."
    for name, label in NOT_FOUND_LABELS.items():
        if message == f"{name} not found":
            return f"Không tìm thấy {label}."
    version = re.fullmatch(r"Expected version (\d+), but current version is (\d+|None)", message)
    if version:
        current = version.group(2) if version.group(2) != "None" else "chưa có"
        return f"Phiên bản yêu cầu là {version.group(1)}, nhưng phiên bản hiện tại là {current}."
    unknown_fields = re.fullmatch(r"Unknown field\(s\): (.+)", message)
    if unknown_fields:
        return f"Trường dữ liệu không được hỗ trợ: {unknown_fields.group(1)}."
    for prefix, translation in (
        ("Missing required field(s): ", "Thiếu trường bắt buộc: "),
        ("Cannot edit restricted fields: ", "Không thể chỉnh sửa các trường bị hạn chế: "),
        ("Unsupported sort_by field: ", "Trường sắp xếp không được hỗ trợ: "),
        ("Unsupported invoice type: ", "Loại hóa đơn không được hỗ trợ: "),
        ("Unsupported assignable role: ", "Vai trò không thể được gán: "),
        ("Unsupported history entity type: ", "Loại đối tượng lịch sử không được hỗ trợ: "),
        ("Unsupported snapshot entity_type: ", "Loại đối tượng phiên bản không được hỗ trợ: "),
        ("Unsupported trash entity type: ", "Loại đối tượng trong thùng rác không được hỗ trợ: "),
    ):
        if message.startswith(prefix) and message[len(prefix):]:
            return translation + message[len(prefix):]
    transition = re.fullmatch(r"Invalid transition from (\w+) to (\w+)", message)
    if transition:
        return f"Không thể chuyển trạng thái từ {display_value(transition.group(1))} sang {display_value(transition.group(2))}."
    match = re.fullmatch(
        r"(\w+) (is required|must be at most (\d+) characters|must not exceed (\d+)|"
        r"must be at least (\d+)|must be a valid ISO date(?: \(YYYY-MM-DD\))?|"
        r"must be an ISO date(?: string)?|must be an ISO datetime|must be a string|"
        r"must be a non-empty string|must be an object|must be an integer|"
        r"must be a non-negative integer|must be positive|cannot be negative|"
        r"must be a valid UUID|must be a decimal number|must be a non-negative amount|"
        r"must be a non-negative amount within Numeric\(12, 2\)|must have at most two decimal places)",
        message,
    )
    if match:
        label = FIELD_LABELS.get(match.group(1), match.group(1))
        if match.group(2) == "is required":
            return f"Vui lòng nhập {label.lower() if match.group(1) in FIELD_LABELS else label}."
        if match.group(3):
            return f"{label} không được vượt quá {match.group(3)} ký tự."
        if match.group(4):
            return f"{label} không được vượt quá {match.group(4)}."
        if match.group(5):
            return f"{label} phải từ {match.group(5)} trở lên."
        rules = {
            "must be a string": "phải là văn bản",
            "must be a non-empty string": "phải là văn bản không rỗng",
            "must be an object": "phải là đối tượng",
            "must be an integer": "phải là số nguyên",
            "must be a non-negative integer": "phải là số nguyên không âm",
            "must be positive": "phải lớn hơn 0",
            "cannot be negative": "không được âm",
            "must be a valid UUID": "phải là UUID hợp lệ",
            "must be a valid ISO date": "phải là ngày ISO hợp lệ",
            "must be a valid ISO date (YYYY-MM-DD)": "phải là ngày ISO hợp lệ (YYYY-MM-DD)",
            "must be an ISO date": "phải là ngày ISO hợp lệ",
            "must be an ISO date string": "phải là chuỗi ngày ISO hợp lệ",
            "must be an ISO datetime": "phải là ngày giờ ISO hợp lệ",
            "must be a decimal number": "phải là số thập phân",
            "must be a non-negative amount": "phải là số tiền không âm",
            "must be a non-negative amount within Numeric(12, 2)": "phải là số tiền không âm trong giới hạn Numeric(12, 2)",
            "must have at most two decimal places": "chỉ được có tối đa hai chữ số thập phân",
        }
        return f"{label} {rules[match.group(2)]}."
    choices = re.fullmatch(r"(\w+) must be one of ([A-Z_, ]+)", message)
    if choices:
        label = FIELD_LABELS.get(choices.group(1), choices.group(1))
        values = ", ".join(display_value(value.strip()) for value in choices.group(2).split(","))
        return f"{label} phải là một trong các giá trị: {values}."
    return message


def display_value(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    return DISPLAY_VALUES.get(text, text)


class ApiError(RuntimeError):
    def __init__(self, message: str, *, status_code: int, code: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.cookie_jar = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookie_jar))
        self.csrf_token: str | None = None

    def set_csrf_token(self, token: str | None) -> None:
        self.csrf_token = token

    def request(self, path: str, method: str = "GET", body: dict | None = None) -> dict:
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        if method.upper() not in {"GET", "HEAD", "OPTIONS"} and self.csrf_token:
            headers["X-CSRF-Token"] = self.csrf_token

        request = Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method.upper(),
        )
        try:
            with self.opener.open(request, timeout=10) as response:
                payload = response.read()
                return json.loads(payload) if payload else {}
        except HTTPError as error:
            try:
                payload = json.loads(error.read().decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                payload = {}
            api_error = payload.get("error", {}) if isinstance(payload, dict) else {}
            message = api_error.get("message") if isinstance(api_error, dict) else None
            code = api_error.get("code") if isinstance(api_error, dict) else None
            raise ApiError(
                api_message(message) if isinstance(message, str) and message else f"Yêu cầu thất bại ({error.code}).",
                status_code=error.code,
                code=code,
            ) from error
        except URLError as error:
            raise ApiError("Không thể kết nối máy chủ Flask.", status_code=0) from error


def get_api() -> ApiClient:
    api = api_sessions.get(app.storage.user.get("api_key", ""))
    if api is None:
        raise RuntimeError("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
    return api


def current_user() -> dict | None:
    return app.storage.user.get("user")


def protect_page() -> bool:
    if current_user() and app.storage.user.get("api_key") in api_sessions:
        return True
    ui.navigate.to("/")
    return False


def load_page_data(api: ApiClient, path: str, page: int, page_size: int = 15) -> tuple[dict, int]:
    separator = "&" if "?" in path else "?"
    while True:
        data = api.request(f"{path}{separator}{urlencode({'page': page, 'page_size': page_size})}")
        if not isinstance(data, dict):
            raise RuntimeError("Dữ liệu danh sách không hợp lệ.")
        items = data.get("items")
        total = data.get("total")
        if (
            not isinstance(items, list)
            or any(not isinstance(item, dict) for item in items)
            or not isinstance(total, int)
            or isinstance(total, bool)
            or total < 0
        ):
            raise RuntimeError("Dữ liệu danh sách không hợp lệ.")
        last_page = max(1, (total + page_size - 1) // page_size)
        if page <= last_page:
            return data, page
        page = last_page


def load_page(api: ApiClient, path: str, page: int, page_size: int = 15) -> tuple[list[dict], int, int]:
    data, page = load_page_data(api, path, page, page_size)
    return data["items"], page, data["total"]


def pagination_controls(on_page, *, page_size: int = 15):
    state = {"page": 1}
    with ui.row().classes("w-full items-center"):
        previous = ui.button("Trước", on_click=lambda: on_page(state["page"] - 1)).props("outline no-caps")
        summary = ui.label()
        following = ui.button("Tiếp", on_click=lambda: on_page(state["page"] + 1)).props("outline no-caps")

    def update(page: int, total: int) -> None:
        state["page"] = page
        pages = max(1, (total + page_size - 1) // page_size)
        summary.text = f"Trang {page} / {pages} · {total} bản ghi"
        previous.set_enabled(page > 1)
        following.set_enabled(page < pages)

    update(1, 0)
    return update


def remote_select(field: dict):
    search = None
    if field.get("searchable"):
        search = ui.input("Tìm kiếm").props("outlined").classes("w-full")
    control = ui.select({}, label=field["label"], value=field.get("value")).props("outlined").classes("w-full")
    if field.get("clearable"):
        control.props("clearable")

    def load_options(page: int = 1) -> None:
        path = field["path"]
        if search and (search.value or "").strip():
            path += f"?{urlencode({'search': search.value.strip()})}"
        try:
            items, page, total = load_page(get_api(), path, page)
            options = {
                item[field.get("id_field", "id")]: field["format"](item)
                for item in items
                if item.get(field.get("id_field", "id"))
            }
            if control.value and control.value in control.options:
                options.setdefault(control.value, control.options[control.value])
            control.options = options
            control.update()
            update_options_pagination(page, total)
        except (RuntimeError, KeyError) as error:
            notify_error(error)

    if search:
        ui.button("Tìm kiếm", icon="search", on_click=lambda: load_options()).props("flat no-caps")
    update_options_pagination = pagination_controls(load_options)
    load_options()
    return control


def open_form_dialog(
    title: str,
    fields: list[dict],
    on_submit,
    *,
    submit_label: str = "Lưu",
) -> None:
    dialog = ui.dialog()
    controls = {}
    with dialog, ui.card().classes("nice-card w-full q-pa-lg").style("max-width: 38rem"):
        ui.label(title).classes("nice-title text-xl")
        for field in fields:
            if field.get("kind") == "remote_select":
                control = remote_select(field)
            elif field.get("kind") == "select":
                control = ui.select(
                    field["options"],
                    label=field["label"],
                    value=field.get("value"),
                ).props("outlined").classes("w-full")
                if field.get("clearable"):
                    control.props("clearable")
            elif field.get("kind") == "textarea":
                control = ui.textarea(
                    field["label"], value=field.get("value", "")
                ).props("outlined").classes("w-full")
            else:
                control = ui.input(
                    field["label"], value=field.get("value", "")
                ).props("outlined").classes("w-full")
                if field.get("input_type"):
                    control.props(f"type={field['input_type']}")
            controls[field["name"]] = control

        def submit() -> None:
            values = {}
            for field in fields:
                value = controls[field["name"]].value
                if field.get("required", True) and (
                    value is None or (isinstance(value, str) and not value.strip())
                ):
                    ui.notify(f"Vui lòng nhập {field['label'].lower()}.", type="warning")
                    return
                values[field["name"]] = value.strip() if isinstance(value, str) else value
            try:
                on_submit(values)
            except (RuntimeError, ValueError) as error:
                notify_error(error)
                return
            dialog.close()

        with ui.row().classes("w-full justify-end q-mt-md"):
            ui.button("Hủy", on_click=dialog.close).props("flat no-caps")
            ui.button(submit_label, on_click=submit).props("unelevated no-caps")
    dialog.open()


def notify_error(error: Exception) -> None:
    if isinstance(error, ApiError) and error.status_code == 409:
        dialog = ui.dialog()
        with dialog, ui.card().classes("nice-card q-pa-lg"):
            ui.label(str(error))
            ui.label("Hãy kiểm tra dữ liệu hoặc tải lại trước khi thử lại.")
            with ui.row().classes("w-full justify-end q-mt-md"):
                ui.button("Đóng", on_click=dialog.close).props("flat no-caps")
                ui.button("Tải lại", on_click=ui.navigate.reload).props("unelevated no-caps")
        dialog.open()
        return
    message = api_message(str(error)) if isinstance(error, ValueError) else str(error)
    ui.notify(message, type="negative")


def crud_table(rows: list[dict], columns: list[dict], on_edit, on_delete):
    table = ui.table(
        columns=columns + [{"name": "actions", "label": "Thao tác", "field": "id"}],
        rows=rows,
        row_key="id",
        pagination={"rowsPerPage": 15},
    ).props('flat no-data-label="Không có dữ liệu"').classes("nice-card w-full")
    for column in columns:
        if column["field"] in {"status", "gender_designation", "availability_status"}:
            table.add_slot(
                f'body-cell-{column["name"]}',
                f'<q-td :props="props">{{{{ ({json.dumps(DISPLAY_VALUES, ensure_ascii=False)})[props.value] ?? props.value }}}}</q-td>',
            )
    table.add_slot(
        "body-cell-actions",
        r"""
        <q-td :props="props">
          <q-btn dense flat round icon="edit" aria-label="Chỉnh sửa"
            @click="$parent.$emit('edit', props.row)" />
          <q-btn dense flat round color="negative" icon="delete" aria-label="Xóa mềm"
            @click="$parent.$emit('delete', props.row)" />
        </q-td>
        """,
    )
    table.on("edit", lambda event: on_edit(event.args))
    table.on("delete", lambda event: on_delete(event.args))
    return table


def reason_dialog(title: str, on_submit) -> None:
    open_form_dialog(
        title,
        [{"name": "reason", "label": "Lý do", "kind": "textarea"}],
        lambda values: on_submit(values["reason"]),
        submit_label="Xác nhận",
    )


def datetime_to_utc(value: str) -> str:
    if not value:
        raise ValueError("Vui lòng nhập ngày giờ.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Ngày giờ không hợp lệ.") from error
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc).isoformat()


def _student_list_path(search: str, *, page: int, page_size: int) -> str:
    params = {"page": page, "page_size": page_size}
    if search.strip():
        params["search"] = search.strip()
    return f"/students?{urlencode(params)}"


def _student_pagination_state(
    *, page: int, total: int, page_size: int
) -> tuple[int, int, bool, bool]:
    total_pages = max(1, (total + page_size - 1) // page_size)
    current_page = min(max(page, 1), total_pages)
    return current_page, total_pages, current_page > 1, current_page < total_pages


def navigation_items(role: str) -> list[tuple[str, str, str]]:
    common = [("Tổng quan", "/dashboard", "dashboard")]
    if role == "STUDENT":
        return common + [
            ("Hồ sơ", "/profile", "person"),
            ("Đơn nội trú", "/applications", "assignment"),
            ("Hợp đồng", "/contracts", "description"),
            ("Hóa đơn", "/invoices", "receipt_long"),
            ("Sự cố", "/incidents", "report_problem"),
            ("Thông báo", "/announcements", "campaign"),
        ]
    return common + [
        ("Sinh viên", "/students", "groups"),
        ("Cơ sở vật chất", "/facilities", "domain"),
        ("Kỳ nội trú", "/periods", "calendar_month"),
        ("Đơn đăng ký", "/applications", "assignment"),
        ("Hợp đồng", "/contracts", "description"),
        ("Thu phí", "/billing", "payments"),
        ("Sự cố", "/incidents", "report_problem"),
        ("Thông báo", "/announcements", "campaign"),
        ("Thùng rác", "/trash", "delete_sweep"),
        ("Lịch sử", "/history", "history"),
        *([("Kiểm toán", "/audit", "fact_check")] if role == "ADMIN" else []),
    ]


def page_css() -> None:
    ui.add_head_html("""
    <style>
      :root { --nice-navy:#10334f; --nice-blue:#2574a7; --nice-bg:#f3f7fa; --nice-border:#dde5ec; }
      body { background: var(--nice-bg); color:#17212b; font-family:'Segoe UI', Inter, sans-serif; }
      .nice-shell { min-height:100vh; }
      .nice-header { background:rgba(255,255,255,.96)!important; color:#17212b!important; border-bottom:1px solid var(--nice-border); backdrop-filter:blur(12px); }
      .nice-brand { display:flex; align-items:center; gap:.75rem; }
      .nice-brand-mark { width:42px; height:42px; border-radius:12px; display:grid; place-items:center; background:var(--nice-navy); color:white; font-weight:800; box-shadow:0 8px 18px rgba(16,51,79,.18); }
      .nice-drawer { background:white!important; border-right:1px solid var(--nice-border); }
      .nice-nav { border-radius:10px; color:#536577!important; font-weight:650; margin:.12rem .5rem; }
      .nice-nav:hover, .nice-nav.active { background:#eaf4fb!important; color:var(--nice-navy)!important; }
      .nice-nav .q-btn__content { justify-content:flex-start; gap:.75rem; }
      .nice-nav { width:calc(100% - 1rem); text-align:left; }
      .nice-page { width:min(100% - 2rem, 82rem); margin:1.5rem auto 3rem; }
      .nice-page-heading { width:min(100% - 2rem, 82rem); margin:1.75rem auto 0; }
      .nice-card { border:1px solid rgba(221,229,236,.9)!important; border-radius:18px!important; box-shadow:0 16px 40px rgba(27,62,88,.08)!important; }
      .nice-card .q-table thead { background:#f6f9fc; }
      .nice-card .q-table th { color:#667789; font-weight:700; }
      .nice-card .q-table td { color:#334c60; }
      .nice-card .q-table tbody tr:hover { background:#f5fafc; }
      .nice-card .q-table__bottom { color:#667789; }
      .nice-intro { background:linear-gradient(115deg,#10334f,#206484); color:white; padding:1.5rem; border-radius:18px; }
      .nice-intro .q-btn { background:white!important; color:#10334f!important; }
      .nice-stat-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:1rem; width:100%; }
      .nice-stat-grid .nice-stat { width:100%; }
      .nice-title { color:var(--nice-navy); font-weight:800!important; letter-spacing:-.025em; }
      .nice-muted { color:#667789; }
      .nice-stat { min-height:112px; }
      .nice-stat-value { color:var(--nice-navy)!important; font-size:1.55rem!important; font-weight:800!important; }
      .nice-login { min-height:100vh; background:radial-gradient(circle at 85% 15%,rgba(91,192,190,.16),transparent 24rem),linear-gradient(135deg,#f6f9fb,#eaf4fb); }
      .nice-login-card { width:min(420px, calc(100vw - 2rem)); border-radius:22px!important; }
      .nice-login-art { width:min(520px,40vw); height:420px; border-radius:28px; background:linear-gradient(145deg,#174a68,#10334f); box-shadow:0 28px 60px rgba(16,51,79,.22); display:grid; place-items:center; color:white; }
      .nice-login-art span { font-size:3.25rem; font-weight:850; letter-spacing:.04em; }
      @media (max-width:900px) { .nice-stat-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } }
      @media (max-width:760px) { .nice-page, .nice-page-heading { width:calc(100% - 1.25rem); } .nice-login-art { display:none!important; } }
      @media (max-width:420px) { .nice-stat-grid { grid-template-columns:1fr; } }
    </style>
    """)
    ui.colors(primary="#10334f", secondary="#2574a7")


def metric_card(label: str, value: str) -> None:
    with ui.card().classes("nice-card nice-stat"):
        ui.label(label.upper()).classes("nice-muted text-xs font-bold tracking-wide")
        ui.label(value).classes("nice-stat-value q-mt-sm")


def shell(title: str) -> None:
    page_css()
    user = current_user() or {}
    role = str(user.get("role", ""))
    role_label = "Quản trị viên" if role == "ADMIN" else "Quản lý" if role == "MANAGER" else "Sinh viên"

    with ui.header().classes("nice-header items-center q-px-md"):
        ui.button(icon="menu", on_click=lambda: left_drawer.toggle()).props("flat round dense aria-label='Mở menu'")
        with ui.row().classes("nice-brand items-center"):
            ui.label("KT").classes("nice-brand-mark")
            with ui.column().classes("gap-0"):
                ui.label("Ký túc xá").classes("text-base font-bold")
                ui.label("DORMITORY HUB").classes("nice-muted text-[10px] tracking-widest")
        ui.space()
        ui.label(role_label).classes("nice-muted text-sm")
        ui.button("Đăng xuất", icon="logout", on_click=logout).props("flat no-caps")

    left_drawer = ui.left_drawer(value=None, bordered=True).classes("nice-drawer")
    with left_drawer:
        ui.label("KHÔNG GIAN LÀM VIỆC").classes("nice-muted text-xs font-bold q-pa-md")
        for label, path, icon in navigation_items(role):
            ui.button(label, icon=icon, on_click=lambda target=path: ui.navigate.to(target)).props(
                "flat no-caps align=left"
            ).classes(f"nice-nav q-px-md q-py-sm {'active' if context.client.page.path == path else ''}")

    ui.label(title).classes("nice-page-heading nice-title text-3xl")


def logout() -> None:
    try:
        get_api().request("/auth/logout", "POST", {})
    except RuntimeError as error:
        ui.notify(f"Không thể đăng xuất: {error}", type="negative")
        return
    api_sessions.pop(app.storage.user.get("api_key", ""), None)
    app.storage.user.clear()
    ui.navigate.to("/")
    ui.notify("Đã đăng xuất.", type="positive")


def save_session(api: ApiClient, data: dict) -> None:
    api.set_csrf_token(data.get("csrf_token"))
    old_key = app.storage.user.get("api_key", "")
    api_sessions.pop(old_key, None)
    key = secrets.token_urlsafe(32)
    api_sessions[key] = api
    app.storage.user["api_key"] = key
    app.storage.user["user"] = data["user"]


@ui.page("/", title="Đăng nhập - Ký túc xá")
def login_page() -> None:
    page_css()
    with ui.row().classes("nice-login items-center justify-around w-full"):
        with ui.card().classes("nice-card nice-login-card q-pa-lg"):
            ui.label("Ký túc xá").classes("nice-title text-2xl")
            ui.label("Đăng nhập hệ thống quản lý").classes("nice-muted q-mb-md")
            email = ui.input("Email", placeholder="you@example.com").props("outlined").classes("w-full")
            password = ui.input("Mật khẩu", password=True, password_toggle_button=True).props("outlined").classes("w-full q-mt-sm")
            error_label = ui.label("").classes("text-red-7 text-sm")

            def submit() -> None:
                error_label.text = ""
                try:
                    api = ApiClient(API_BASE)
                    data = api.request("/auth/login", "POST", {
                        "email": email.value.strip(),
                        "password": password.value,
                    })
                    save_session(api, data)
                    ui.navigate.to("/dashboard")
                except (RuntimeError, KeyError) as error:
                    error_label.text = str(error)

            ui.button("Đăng nhập", icon="login", on_click=submit).props("unelevated no-caps").classes("w-full q-mt-md")
            ui.button(
                "Đăng ký sinh viên",
                icon="person_add",
                on_click=lambda: ui.navigate.to("/register"),
            ).props("flat no-caps").classes("w-full")
        with ui.element("div").classes("nice-login-art"):
            ui.label("DORMITORY\nHUB")


@ui.page("/register", title="Đăng ký sinh viên - Ký túc xá")
def register_page() -> None:
    page_css()
    with ui.row().classes("nice-login items-center justify-around w-full"):
        with ui.card().classes("nice-card nice-login-card q-pa-lg"):
            ui.label("Tạo tài khoản sinh viên").classes("nice-title text-2xl")
            ui.label("Nhập thông tin tài khoản và hồ sơ.").classes("nice-muted q-mb-md")
            email = ui.input("Email").props("outlined type=email autocomplete=email").classes("w-full")
            password = ui.input("Mật khẩu", password=True, password_toggle_button=True).props(
                "outlined autocomplete=new-password"
            ).classes("w-full")
            student_code = ui.input("Mã sinh viên").props("outlined").classes("w-full")
            full_name = ui.input("Họ và tên").props("outlined").classes("w-full")
            cccd = ui.input("CCCD").props("outlined").classes("w-full")
            date_of_birth = ui.input("Ngày sinh").props("outlined type=date").classes("w-full")
            gender = ui.select(
                {"MALE": "Nam", "FEMALE": "Nữ"},
                label="Giới tính",
            ).props("outlined").classes("w-full")
            phone_number = ui.input("Số điện thoại").props("outlined type=tel autocomplete=tel").classes("w-full")
            address = ui.input("Địa chỉ").props("outlined autocomplete=street-address").classes("w-full")
            faculty = ui.input("Khoa").props("outlined").classes("w-full")
            class_name = ui.input("Lớp").props("outlined").classes("w-full")
            academic_year = ui.input("Khóa học").props("outlined").classes("w-full")
            error_label = ui.label("").classes("text-red-7 text-sm")

            def submit() -> None:
                error_label.text = ""
                profile = {
                    "student_code": student_code.value,
                    "full_name": full_name.value,
                    "cccd": cccd.value,
                    "date_of_birth": date_of_birth.value,
                    "gender": gender.value,
                    "phone_number": phone_number.value,
                    "address": address.value,
                    "faculty": faculty.value,
                    "class_name": class_name.value,
                    "academic_year": academic_year.value,
                }
                if any(not isinstance(value, str) or not value.strip() for value in profile.values()):
                    error_label.text = "Vui lòng nhập đầy đủ thông tin hồ sơ."
                    return
                if not email.value or not email.value.strip() or not password.value:
                    error_label.text = "Vui lòng nhập email và mật khẩu."
                    return
                try:
                    api = ApiClient(API_BASE)
                    data = api.request(
                        "/auth/register",
                        "POST",
                        {"email": email.value.strip(), "password": password.value, "profile": profile},
                    )
                    save_session(api, data)
                    ui.notify("Tạo tài khoản thành công.", type="positive")
                    ui.navigate.to("/dashboard")
                except (RuntimeError, KeyError) as error:
                    error_label.text = str(error)

            ui.button("Tạo tài khoản", icon="person_add", on_click=submit).props(
                "unelevated no-caps"
            ).classes("w-full q-mt-md")
            ui.button("Quay lại đăng nhập", on_click=lambda: ui.navigate.to("/")).props(
                "flat no-caps"
            ).classes("w-full")


@ui.page("/dashboard", title="Tổng quan - Ký túc xá")
def dashboard_page() -> None:
    if not protect_page():
        return
    student = current_user().get("role") == "STUDENT"
    shell("Tổng quan")
    with ui.element("div").classes("nice-page"):
        with ui.row().classes("nice-intro w-full items-center justify-between q-mb-lg"):
            with ui.column().classes("gap-1"):
                ui.label("XIN CHÀO, CHÀO MỪNG TRỞ LẠI").classes("text-xs font-bold tracking-widest")
                ui.label("Không gian quản lý ký túc xá").classes("text-2xl font-bold")
                ui.label("Thông tin nội trú của bạn, trong một nơi.").classes("text-sm")
            ui.button("Xem thông báo", icon="campaign",
                      on_click=lambda: ui.navigate.to("/announcements")).props("unelevated no-caps")
        try:
            if student:
                metrics = [
                    ("Đơn nội trú", "/applications", None),
                    ("Hợp đồng", "/contracts", None),
                    ("Hóa đơn", "/invoices", None),
                    ("Hạn chế đăng ký", "/invoices", "/restrictions?status=ACTIVE"),
                ]
                with ui.element("div").classes("nice-stat-grid"):
                    for label, path, special_path in metrics:
                        if special_path:
                            _, _, count = load_page(get_api(), special_path, 1, page_size=1)
                        else:
                            _, _, count = load_page(get_api(), path, 1, page_size=1)
                        metric_card(label, str(count))
                return
            with ui.row().classes("w-full items-end q-mb-md"):
                date_from = ui.input("Tổng thu từ ngày").props("outlined type=date").classes("w-full")
                date_to = ui.input("Đến ngày").props("outlined type=date").classes("w-full")
                def load_summary() -> None:
                    summary_area.clear()
                    params = {}
                    if date_from.value:
                        params["from"] = date_from.value
                    if date_to.value:
                        params["to"] = date_to.value
                    try:
                        result = get_api().request(
                            f'/dashboard/summary?{urlencode(params)}' if params else "/dashboard/summary"
                        )
                    except (RuntimeError, ValueError) as error:
                        with summary_area:
                            ui.label(f"Không thể tải tổng quan: {error}").classes("text-red-7")
                        return
                    with summary_area:
                        with ui.element("div").classes("nice-stat-grid"):
                            metric_card("Sinh viên nội trú", str(result.get("student_count", 0)))
                            metric_card(
                                "Giường đã dùng",
                                f'{result.get("occupied_beds", 0)} / {result.get("total_capacity", 0)}',
                            )
                            metric_card("Phòng còn chỗ", str(result.get("available_rooms", 0)))
                            metric_card("Tổng đã thu", str(result.get("total_collected", 0)))
                        occupancy = round(float(result.get("occupancy_rate", 0)) * 100, 2)
                        with ui.card().classes("nice-card w-full q-mt-md q-pa-md"):
                            ui.label("Tỷ lệ lấp đầy").classes("nice-muted text-sm font-bold")
                            ui.label(f"{occupancy:.2f}%").classes("nice-stat-value")
                            ui.linear_progress(value=min(max(occupancy / 100, 0), 1)).classes("w-full q-mt-sm")
                            ui.label("Trạng thái hóa đơn").classes("nice-title text-lg q-mt-lg")
                            for status, bucket in result.get("payment_status", {}).items():
                                if isinstance(bucket, dict):
                                    ui.label(
                                        f'{display_value(status)}: {bucket.get("count", 0)} hóa đơn · '
                                        f'{bucket.get("amount", 0)}'
                                    ).classes("q-mt-sm")

                ui.button("Áp dụng ngày", icon="filter_alt", on_click=load_summary).props("outline no-caps")
                summary_area = ui.column().classes("w-full")
                load_summary()
        except (RuntimeError, KeyError, TypeError, ValueError) as error:
            ui.label(f"Không thể tải tổng quan: {error}").classes("text-red-7")


@ui.page("/students", title="Sinh viên - Ký túc xá")
def students_page() -> None:
    if not protect_page():
        return
    shell("Quản lý sinh viên")
    with ui.element("div").classes("nice-page"):
        page_size = 15
        actions_area = ui.row().classes("w-full items-center")
        search = ui.input("Tìm theo tên hoặc mã", placeholder="Nhập từ khóa").props("outlined").classes("w-full")
        table = ui.table(
            columns=[
                {"name": "code", "label": "Mã sinh viên", "field": "code", "sortable": True},
                {"name": "name", "label": "Họ và tên", "field": "name", "sortable": True},
                {"name": "faculty", "label": "Khoa", "field": "faculty"},
                {"name": "class_name", "label": "Lớp", "field": "class_name"},
                {"name": "actions", "label": "Thao tác", "field": "id"},
            ],
            rows=[],
            row_key="id",
            pagination={"rowsPerPage": page_size},
        ).classes("nice-card w-full q-mt-md")
        table.add_slot(
            "body-cell-actions",
            r"""
            <q-td :props="props">
              <q-btn dense flat round icon="edit" aria-label="Chỉnh sửa"
                @click="$parent.$emit('edit', props.row)" />
              <q-btn dense flat round color="negative" icon="delete" aria-label="Xóa mềm"
                @click="$parent.$emit('delete', props.row)" />
            </q-td>
            """,
        )
        page_state = {"page": 1}

        def load_students(page: int = 1) -> None:
            try:
                search_text = (search.value or "").strip()
                data = get_api().request(
                    _student_list_path(search_text, page=page, page_size=page_size)
                )
                if not isinstance(data, dict):
                    raise RuntimeError("Dữ liệu danh sách sinh viên không hợp lệ.")
                items = data.get("items")
                total = data.get("total")
                if (
                    not isinstance(items, list)
                    or any(not isinstance(item, dict) for item in items)
                    or not isinstance(total, int)
                    or total < 0
                ):
                    raise RuntimeError("Dữ liệu danh sách sinh viên không hợp lệ.")

                current_page, total_pages, has_previous, has_next = _student_pagination_state(
                    page=page, total=total, page_size=page_size
                )
                table.rows = [
                    {
                        "id": item.get("id"),
                        "version_id": item.get("version_id"),
                        "code": item.get("student_code", ""),
                        "name": item.get("full_name", ""),
                        "faculty": item.get("faculty", ""),
                        "class_name": item.get("class_name", ""),
                    }
                    for item in items
                ]
                page_state["page"] = current_page
                page_summary.text = (
                    f"Trang {current_page} / {total_pages} · {total} sinh viên"
                )
                if has_previous:
                    previous_button.enable()
                else:
                    previous_button.disable()
                if has_next:
                    next_button.enable()
                else:
                    next_button.disable()
            except RuntimeError as error:
                ui.notify(str(error), type="negative")

        def create_student() -> None:
            if current_user().get("role") not in {"ADMIN", "MANAGER"}:
                ui.notify("Bạn không có quyền tạo hồ sơ sinh viên.", type="negative")
                return
            fields = [
                {"name": "user_id", "label": "ID tài khoản sinh viên"},
                {"name": "student_code", "label": "Mã sinh viên"},
                {"name": "full_name", "label": "Họ và tên"},
                {"name": "cccd", "label": "CCCD"},
                {"name": "date_of_birth", "label": "Ngày sinh", "input_type": "date"},
                {
                    "name": "gender",
                    "label": "Giới tính",
                    "kind": "select",
                    "options": {"MALE": "Nam", "FEMALE": "Nữ"},
                },
                {"name": "phone_number", "label": "Số điện thoại", "required": False},
                {"name": "address", "label": "Địa chỉ", "required": False},
                {"name": "faculty", "label": "Khoa"},
                {"name": "class_name", "label": "Lớp"},
                {"name": "academic_year", "label": "Khóa học"},
            ]

            def submit(values: dict) -> None:
                get_api().request("/students", "POST", values)
                ui.notify("Đã tạo hồ sơ sinh viên.", type="positive")
                load_students(1)

            open_form_dialog("Tạo hồ sơ sinh viên", fields, submit, submit_label="Tạo hồ sơ")

        def edit_student(row: dict) -> None:
            if current_user().get("role") not in {"ADMIN", "MANAGER"}:
                ui.notify("Bạn không có quyền chỉnh sửa hồ sơ sinh viên.", type="negative")
                return
            try:
                current = get_api().request(
                    f"/students/{row['id']}"
                ).get("student", {})
            except (RuntimeError, KeyError) as error:
                ui.notify(str(error), type="negative")
                return
            fields = [
                {"name": "student_code", "label": "Mã sinh viên", "value": current.get("student_code", "")},
                {"name": "full_name", "label": "Họ và tên", "value": current.get("full_name", "")},
                {"name": "cccd", "label": "CCCD", "value": current.get("cccd", "")},
                {
                    "name": "gender",
                    "label": "Giới tính",
                    "kind": "select",
                    "options": {"MALE": "Nam", "FEMALE": "Nữ"},
                    "value": current.get("gender"),
                },
                {"name": "phone_number", "label": "Số điện thoại", "value": current.get("phone_number", ""), "required": False},
                {"name": "address", "label": "Địa chỉ", "value": current.get("address", ""), "required": False},
                {"name": "faculty", "label": "Khoa", "value": current.get("faculty", "")},
                {"name": "class_name", "label": "Lớp", "value": current.get("class_name", "")},
                {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"},
            ]

            def submit(values: dict) -> None:
                reason = values.pop("reason")
                values["expected_version"] = current.get("version_id", row.get("version_id"))
                values["reason"] = reason
                get_api().request(f"/students/{row['id']}", "PATCH", values)
                ui.notify("Đã cập nhật hồ sơ sinh viên.", type="positive")
                load_students(page_state["page"])

            open_form_dialog("Chỉnh sửa hồ sơ sinh viên", fields, submit)

        def delete_student(row: dict) -> None:
            if current_user().get("role") not in {"ADMIN", "MANAGER"}:
                ui.notify("Bạn không có quyền xóa hồ sơ sinh viên.", type="negative")
                return

            def submit(reason: str) -> None:
                get_api().request(
                    f"/students/{row['id']}",
                    "DELETE",
                    {"expected_version": row.get("version_id", 1), "reason": reason},
                )
                ui.notify("Đã xóa mềm hồ sơ sinh viên.", type="positive")
                load_students(page_state["page"])

            reason_dialog("Xóa mềm hồ sơ sinh viên", submit)

        def manage_roles() -> None:
            if current_user().get("role") != "ADMIN":
                ui.notify("Chỉ quản trị viên được thay đổi vai trò.", type="negative")
                return
            def submit(values: dict) -> None:
                user_id = values.pop("user_id")
                reason = values.pop("reason")
                get_api().request(
                    f"/auth/users/{user_id}/role",
                    "PATCH",
                    {**values, "reason": reason},
                )
                ui.notify("Đã cập nhật vai trò tài khoản.", type="positive")
                ui.navigate.reload()

            open_form_dialog(
                "Quản lý vai trò tài khoản",
                [
                    {
                        "name": "user_id", "label": "Sinh viên", "kind": "remote_select",
                        "path": "/students", "id_field": "user_id", "searchable": True,
                        "format": lambda item: f'{item.get("student_code", "")} – {item.get("full_name", "")}',
                    },
                    {
                        "name": "role",
                        "label": "Vai trò mới",
                        "kind": "select",
                        "options": {"STUDENT": "Sinh viên", "MANAGER": "Quản lý"},
                    },
                    {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"},
                ],
                submit,
            )

        def previous_page() -> None:
            load_students(page_state["page"] - 1)

        def next_page() -> None:
            load_students(page_state["page"] + 1)

        with ui.row().classes("items-center q-mt-sm"):
            previous_button = ui.button("Trước", on_click=previous_page).props("outline no-caps")
            page_summary = ui.label().classes("nice-muted")
            next_button = ui.button("Tiếp", on_click=next_page).props("outline no-caps")
        with actions_area:
            ui.button("Tìm kiếm", icon="search", on_click=lambda: load_students(1)).props("outline no-caps")
            if current_user().get("role") in {"ADMIN", "MANAGER"}:
                ui.button("Thêm sinh viên", icon="add", on_click=create_student).props("unelevated no-caps")
            if current_user().get("role") == "ADMIN":
                ui.button("Quản lý vai trò", icon="manage_accounts", on_click=manage_roles).props("outline no-caps")
        previous_button.disable()
        next_button.disable()
        table.on("edit", lambda event: edit_student(event.args))
        table.on("delete", lambda event: delete_student(event.args))
        load_students()


@ui.page("/applications", title="Đơn đăng ký - Ký túc xá")
def applications_page(app_page: int = 1) -> None:
    if not protect_page():
        return
    shell("Đơn đăng ký nội trú")
    with ui.element("div").classes("nice-page"):
        role = current_user().get("role")
        try:
            api = get_api()
            if role == "STUDENT":
                applications, app_page, app_total = load_page(api, "/applications", max(1, app_page))
                _, _, available_total = load_page(api, "/periods/registration-open?eligible=true", 1, page_size=1)
                _, _, restriction_total = load_page(api, "/restrictions?status=ACTIVE", 1, page_size=1)
                restricted = restriction_total > 0
                ui.label("Gửi đơn nội trú").classes("nice-title text-xl")
                if restricted:
                    ui.label("Tài khoản đang bị hạn chế đăng ký do công nợ.").classes("text-red-7")
                elif not available_total:
                    ui.label("Hiện không có kỳ đủ điều kiện đăng ký.").classes("nice-muted")
                else:
                    def submit_application(values: dict) -> None:
                        values["desired_capacity"] = int(values["desired_capacity"])
                        api.request("/applications", "POST", values)
                        ui.notify("Đã gửi đơn đăng ký.", type="positive")
                        ui.navigate.reload()

                    open_form_dialog(
                        "Tạo đơn đăng ký",
                        [
                            {
                                "name": "stay_period_id",
                                "label": "Kỳ nội trú",
                                "kind": "remote_select",
                                "path": "/periods/registration-open?eligible=true",
                                "format": lambda item: (
                                    f'{item.get("name", "")} '
                                    f'({item.get("starts_on", "")} – {item.get("ends_on", "")})'
                                ),
                            },
                            {
                                "name": "desired_capacity",
                                "label": "Sức chứa mong muốn",
                                "kind": "select",
                                "options": {"4": "4 người", "6": "6 người", "8": "8 người"},
                                "value": "4",
                            },
                        ],
                        submit_application,
                        submit_label="Gửi đơn",
                    )

                ui.label("Đơn của bạn").classes("nice-title text-xl q-mt-lg")
                if not applications:
                    ui.label("Chưa có đơn đăng ký.").classes("nice-muted")
                for application in applications:
                    with ui.card().classes("nice-card w-full q-mb-sm"):
                        ui.label(application.get("stay_period_name") or "Kỳ nội trú").classes("nice-title")
                        ui.label(
                            f'{display_value(application.get("status", ""))} · Nguyện vọng: '
                            f'{application.get("desired_capacity", "")} người'
                        )
                        if application.get("rejection_reason"):
                            ui.label(f'Lý do: {application["rejection_reason"]}').classes("text-red-7")
                        if application.get("status") in {"PENDING", "UNDER_REVIEW"}:
                            def cancel(item: dict = application) -> None:
                                try:
                                    api.request(
                                        f'/applications/{item["id"]}/cancel',
                                        "POST",
                                        {"expected_version": item.get("version_id", 1)},
                                    )
                                    ui.notify("Đã hủy đơn đăng ký.", type="positive")
                                    ui.navigate.reload()
                                except RuntimeError as error:
                                    ui.notify(str(error), type="negative")

                            ui.button("Hủy đơn", icon="cancel", on_click=cancel).props("outline no-caps")
                update_application_pagination = pagination_controls(
                    lambda page: ui.navigate.to(f"/applications?{urlencode({'app_page': page})}")
                )
                update_application_pagination(app_page, app_total)
                return

            filter_status = ui.select(
                {
                    "": "Tất cả trạng thái",
                    "PENDING": "Chờ xử lý",
                    "UNDER_REVIEW": "Đang xét",
                    "APPROVED": "Đã duyệt",
                    "REJECTED": "Từ chối",
                    "CANCELLED": "Đã hủy",
                },
                label="Lọc trạng thái",
                value="",
            ).props("outlined").classes("w-full")
            actions_area = ui.row().classes("w-full items-center")
            application_area = ui.column().classes("w-full")

            def load_manager_applications(page: int = 1) -> None:
                application_area.clear()
                path = "/applications"
                if filter_status.value:
                    path += f'?{urlencode({"status": filter_status.value})}'
                try:
                    items, page, total = load_page(get_api(), path, page)
                    update_application_pagination(page, total)
                except RuntimeError as error:
                    with application_area:
                        ui.label(f"Không thể tải đơn đăng ký: {error}").classes("text-red-7")
                    return
                if not items:
                    with application_area:
                        ui.label("Không có đơn phù hợp.").classes("nice-muted")
                    return
                for application in items:
                    with application_area:
                        with ui.card().classes("nice-card w-full q-mb-md"):
                            ui.label(f'Đơn {application.get("id", "")} · {display_value(application.get("status", ""))}').classes("nice-title")
                            ui.label(f'Nguyện vọng sức chứa: {application.get("desired_capacity", "—")} người')
                            student = application.get("student") or {}
                            ui.label(
                                f'Sinh viên: {student.get("student_code", "")} – '
                                f'{student.get("full_name", "")} · {display_value(student.get("gender", ""))}'
                            )

                            def mutate(action: str, reason: str, extra: dict | None = None, item: dict = application) -> None:
                                body = {
                                    "expected_version": item.get("version_id", 1),
                                    "reason": reason,
                                }
                                if extra:
                                    body.update(extra)
                                get_api().request(f'/applications/{item["id"]}/{action}', "POST", body)
                                ui.notify("Đã cập nhật đơn đăng ký.", type="positive")
                                ui.navigate.reload()

                            if application.get("status") == "PENDING":
                                def begin_review(item: dict = application) -> None:
                                    reason_dialog(
                                        "Lý do bắt đầu xét duyệt",
                                        lambda reason: mutate("review", reason, item=item),
                                    )

                                ui.button("Bắt đầu xét duyệt", on_click=begin_review).props("outline no-caps")

                            if application.get("status") in {"PENDING", "UNDER_REVIEW"}:
                                def reject(item: dict = application) -> None:
                                    reason_dialog(
                                        "Lý do từ chối đơn",
                                        lambda reason: mutate("reject", reason, item=item),
                                    )

                                ui.button("Từ chối", icon="block", on_click=reject).props("flat color=negative no-caps")

                            if application.get("status") == "UNDER_REVIEW":
                                def approve(item: dict = application) -> None:
                                    fields = [
                                        {
                                            "name": "room_id", "label": "Phòng đủ điều kiện",
                                            "kind": "remote_select",
                                            "path": f'/applications/{item["id"]}/room-options',
                                            "format": lambda room: (
                                                f'{room.get("zone_code", "")} / {room.get("floor_code", "")} / '
                                                f'{room.get("code", "")} · {room.get("occupancy", 0)}/'
                                                f'{room.get("capacity", 0)} · '
                                                f'{display_value(room.get("effective_gender_designation")) or "Không giới hạn"}'
                                            ),
                                        },
                                        {"name": "due_at", "label": "Hạn thanh toán", "input_type": "datetime-local"},
                                        {"name": "reason", "label": "Lý do duyệt", "kind": "textarea"},
                                    ]

                                    def submit(values: dict) -> None:
                                        mutate(
                                            "approve",
                                            values["reason"],
                                            {
                                                "room_id": values["room_id"],
                                                "due_at": datetime_to_utc(values["due_at"]),
                                            },
                                            item,
                                        )

                                    open_form_dialog("Duyệt và phân phòng", fields, submit, submit_label="Duyệt")

                                ui.button("Duyệt và chọn phòng", icon="check", on_click=approve).props(
                                    "unelevated no-caps"
                                )

            with actions_area:
                ui.button("Lọc", icon="filter_alt", on_click=lambda: load_manager_applications()).props("outline no-caps")
            update_application_pagination = pagination_controls(load_manager_applications)
            load_manager_applications()
        except (RuntimeError, KeyError, TypeError) as error:
            ui.notify(f"Không thể tải đơn đăng ký: {error}", type="negative")


@ui.page("/contracts", title="Hợp đồng - Ký túc xá")
def contracts_page(contract_page: int = 1, transfer_page: int = 1) -> None:
    if not protect_page():
        return
    shell("Hợp đồng")
    with ui.element("div").classes("nice-page"):
        try:
            api = get_api()
            role = current_user().get("role")
            contracts, contract_page, contract_total = load_page(api, "/contracts", max(1, contract_page))

            def go_to_page(*, contracts_number: int, transfers_number: int) -> None:
                ui.navigate.to(
                    f"/contracts?{urlencode({'contract_page': contracts_number, 'transfer_page': transfers_number})}"
                )

            if role == "STUDENT":
                if not contracts:
                    ui.label("Chưa có hợp đồng.").classes("nice-muted")
                for contract in contracts:
                    with ui.card().classes("nice-card w-full q-mb-md"):
                        room = contract.get("room") or {}
                        ui.label(f'Hợp đồng {contract.get("id", "")}').classes("nice-title text-lg")
                        ui.label(f'Trạng thái: {display_value(contract.get("status", ""))}')
                        ui.label(
                            f'Phòng: {room.get("zone", "")} / {room.get("floor", "")} / '
                            f'{room.get("code", contract.get("current_room_id", ""))}'
                        )
                        ui.label(
                            f'{contract.get("starts_on", "")} – {contract.get("ends_on", "")}'
                        ).classes("nice-muted")
                        if contract.get("status") != "ACTIVE":
                            continue
                        if contract.get("has_pending_transfer"):
                            ui.label("Yêu cầu chuyển phòng đang chờ xét duyệt.").classes("nice-muted")
                            continue
                        def request_transfer(item: dict = contract) -> None:
                            def submit(values: dict) -> None:
                                api.request(
                                    f'/contracts/{item["id"]}/transfer-requests',
                                    "POST",
                                    {
                                        "target_room_id": values["target_room_id"],
                                        "expected_version": item.get("version_id", 1),
                                        "reason": values["reason"],
                                    },
                                )
                                ui.notify("Đã gửi yêu cầu chuyển phòng.", type="positive")
                                ui.navigate.reload()

                            open_form_dialog(
                                "Yêu cầu chuyển phòng",
                                [
                                    {
                                        "name": "target_room_id", "label": "Phòng muốn chuyển đến",
                                        "kind": "remote_select",
                                        "path": f'/contracts/{item["id"]}/transfer-room-options',
                                        "format": lambda room: (
                                            f'{room.get("zone", "")} / {room.get("floor", "")} / '
                                            f'{room.get("code", "")} ({room.get("capacity", "")} người)'
                                        ),
                                    },
                                    {"name": "reason", "label": "Lý do chuyển", "kind": "textarea"},
                                ],
                                submit,
                                submit_label="Gửi yêu cầu",
                            )

                        ui.button("Yêu cầu chuyển phòng", icon="swap_horiz", on_click=request_transfer).props(
                            "outline no-caps"
                        )
                update_contract_pagination = pagination_controls(
                    lambda page: go_to_page(contracts_number=page, transfers_number=1)
                )
                update_contract_pagination(contract_page, contract_total)
                return

            transfers, transfer_page, transfer_total = load_page(
                api, "/transfer-requests?status=PENDING", max(1, transfer_page)
            )
            ui.label("Yêu cầu chuyển phòng").classes("nice-title text-xl")
            if not transfers:
                ui.label("Không có yêu cầu đang chờ.").classes("nice-muted")
            for transfer in transfers:
                with ui.card().classes("nice-card w-full q-mb-sm"):
                    ui.label(
                        f'Hợp đồng {transfer.get("contract_id", "")} · '
                        f'{transfer.get("from_room_id", "")} → {transfer.get("to_room_id", "")}'
                    ).classes("nice-title")
                    ui.label(f'Lý do sinh viên: {transfer.get("reason", "")}').classes("nice-muted")
                    if transfer.get("contract_version") is None:
                        ui.label("Không tìm thấy phiên bản hợp đồng; hãy tải lại dữ liệu.").classes("text-red-7")
                        continue

                    def decide_transfer(
                        action: str,
                        transfer_item: dict = transfer,
                    ) -> None:
                        def submit(reason: str) -> None:
                            result = api.request(
                                f'/transfer-requests/{transfer_item["id"]}/{action}',
                                "POST",
                                {
                                    "expected_version": transfer_item["contract_version"],
                                    "reason": reason,
                                },
                            )
                            adjustment = result.get("adjustment")
                            note = (
                                f' · Điều chỉnh: {display_value(adjustment.get("kind"))} {adjustment.get("amount")}'
                                if adjustment else ""
                            )
                            ui.notify(f"Đã cập nhật yêu cầu chuyển phòng{note}.", type="positive")
                            ui.navigate.reload()

                        reason_dialog(
                            "Lý do duyệt chuyển phòng" if action == "approve" else "Lý do từ chối chuyển phòng",
                            submit,
                        )

                    ui.button(
                        "Duyệt",
                        icon="check",
                        on_click=lambda item=transfer: decide_transfer("approve", item),
                    ).props("unelevated no-caps")
                    ui.button(
                        "Từ chối",
                        icon="block",
                        on_click=lambda item=transfer: decide_transfer("reject", item),
                    ).props("flat color=negative no-caps")

            update_transfer_pagination = pagination_controls(
                lambda page: go_to_page(contracts_number=contract_page, transfers_number=page)
            )
            update_transfer_pagination(transfer_page, transfer_total)
            ui.label("Hợp đồng").classes("nice-title text-xl q-mt-lg")
            if not contracts:
                ui.label("Không có hợp đồng.").classes("nice-muted")
            for contract in contracts:
                room = contract.get("room") or {}
                with ui.card().classes("nice-card w-full q-mb-md"):
                    ui.label(f'Hợp đồng {contract.get("id", "")} · {display_value(contract.get("status", ""))}').classes("nice-title")
                    ui.label(
                        f'Sinh viên: {contract.get("student_name", contract.get("student_id", ""))} · '
                        f'Phòng: {room.get("zone", "")} / {room.get("floor", "")} / '
                        f'{room.get("code", contract.get("current_room_id", ""))}'
                    )
                    ui.label(f'{contract.get("starts_on", "")} – {contract.get("ends_on", "")}').classes("nice-muted")
                    if contract.get("status") == "PENDING_PAYMENT":
                        ui.label("Chỉ xác nhận hủy sau khi đủ điều kiện quá hạn bảy ngày.").classes("nice-muted")

                        def confirm_cancel(item: dict = contract) -> None:
                            def submit(reason: str) -> None:
                                application = api.request(
                                    f'/applications/{item["application_id"]}'
                                ).get("application", {})
                                api.request(
                                    f'/contracts/{item["id"]}/confirm-cancel',
                                    "POST",
                                    {
                                        "expected_version": item.get("version_id", 1),
                                        "application_expected_version": application.get("version_id", 1),
                                        "reason": reason,
                                    },
                                )
                                ui.notify("Đã xác nhận hủy hợp đồng chưa thanh toán.", type="positive")
                                ui.navigate.reload()

                            reason_dialog("Lý do xác nhận hủy hợp đồng", submit)

                        ui.button("Xác nhận hủy chưa thanh toán", on_click=confirm_cancel).props("outline no-caps")
                    elif contract.get("status") == "ACTIVE":
                        def checkout(item: dict = contract) -> None:
                            def submit(values: dict) -> None:
                                result = api.request(
                                    f'/contracts/{item["id"]}/checkout',
                                    "POST",
                                    {
                                        "effective_on": values["effective_on"],
                                        "closing_meter_kwh": int(values["closing_meter_kwh"]),
                                        "reason": values["reason"],
                                        "expected_version": item.get("version_id", 1),
                                    },
                                )
                                adjustment = result.get("adjustment")
                                ui.notify(
                                    "Đã xác nhận trả phòng."
                                    + (f' Điều chỉnh: {display_value(adjustment.get("kind"))} {adjustment.get("amount")}.'
                                       if adjustment else ""),
                                    type="positive",
                                )
                                ui.navigate.reload()

                            open_form_dialog(
                                "Xác nhận trả phòng",
                                [
                                    {"name": "effective_on", "label": "Ngày trả phòng", "input_type": "date"},
                                    {"name": "closing_meter_kwh", "label": "Chỉ số điện cuối", "input_type": "number"},
                                    {"name": "reason", "label": "Lý do", "kind": "textarea"},
                                ],
                                submit,
                                submit_label="Xác nhận",
                            )

                        def terminate(item: dict = contract) -> None:
                            def submit(values: dict) -> None:
                                api.request(
                                    f'/contracts/{item["id"]}/terminate',
                                    "POST",
                                    {
                                        **values,
                                        "expected_version": item.get("version_id", 1),
                                    },
                                )
                                ui.notify("Đã kết thúc hợp đồng.", type="positive")
                                ui.navigate.reload()

                            open_form_dialog(
                                "Kết thúc hợp đồng",
                                [
                                    {"name": "effective_on", "label": "Ngày hiệu lực", "input_type": "date"},
                                    {
                                        "name": "termination_type",
                                        "label": "Loại kết thúc",
                                        "kind": "select",
                                        "options": {"EXPIRED": "Hết hạn", "VIOLATION": "Vi phạm"},
                                    },
                                    {"name": "reason", "label": "Lý do", "kind": "textarea"},
                                ],
                                submit,
                                submit_label="Kết thúc",
                            )

                        ui.button("Trả phòng", icon="logout", on_click=checkout).props("outline no-caps")
                        ui.button("Kết thúc hợp đồng", icon="event_busy", on_click=terminate).props(
                            "flat no-caps"
                        )
            update_contract_pagination = pagination_controls(
                lambda page: go_to_page(contracts_number=page, transfers_number=transfer_page)
            )
            update_contract_pagination(contract_page, contract_total)
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/incidents", title="Sự cố - Ký túc xá")
def incidents_page(incident_page: int = 1) -> None:
    if not protect_page():
        return
    shell("Sự cố")
    with ui.element("div").classes("nice-page"):
        try:
            role = current_user().get("role")
            incidents, incident_page, incident_total = load_page(
                get_api(), "/incidents", max(1, incident_page)
            )
            if role == "STUDENT":
                def create_incident() -> None:
                    open_form_dialog(
                        "Gửi phản ánh sự cố",
                        [{"name": "description", "label": "Mô tả sự cố", "kind": "textarea"}],
                        lambda values: submit_incident(values),
                        submit_label="Gửi phản ánh",
                    )

                def submit_incident(values: dict) -> None:
                    get_api().request("/incidents", "POST", {"description": values["description"]})
                    ui.notify("Đã gửi phản ánh.", type="positive")
                    ui.navigate.reload()

                ui.button("Gửi phản ánh", icon="add", on_click=create_incident).props("unelevated no-caps")
            if not incidents:
                ui.label("Không có sự cố.").classes("nice-muted")
            next_states = {
                "SUBMITTED": ("RECEIVED", "Tiếp nhận"),
                "RECEIVED": ("IN_PROGRESS", "Bắt đầu xử lý"),
                "IN_PROGRESS": ("RESOLVED", "Đánh dấu đã xử lý"),
                "RESOLVED": ("CLOSED", "Đóng sự cố"),
            }
            for incident in incidents:
                with ui.card().classes("nice-card w-full q-mb-md"):
                    ui.label(f'Sự cố · {display_value(incident.get("status", ""))}').classes("nice-title text-lg")
                    ui.label(incident.get("description", ""))
                    with ui.expansion("Lịch sử xử lý") as history_expansion:
                        history_area = ui.column().classes("w-full")

                    def load_incident_history(event, item: dict = incident, target=history_area) -> None:
                        if not event.value:
                            return
                        target.clear()
                        try:
                            events = get_api().request(f'/incidents/{item["id"]}').get("events", [])
                            with target:
                                if not events:
                                    ui.label("Chưa có sự kiện.").classes("nice-muted")
                                for entry in events:
                                    ui.label(
                                        f'{entry.get("created_at", "")} · {display_value(entry.get("to_status", ""))} · '
                                        f'{entry.get("note") or "—"}'
                                    )
                        except RuntimeError as error:
                            with target:
                                ui.label(f"Không thể tải lịch sử: {error}").classes("text-red-7")

                    history_expansion.on_value_change(load_incident_history)
                    if role == "STUDENT" and incident.get("status") != "CLOSED":
                        def close_incident(item: dict = incident) -> None:
                            reason_dialog(
                                "Ghi chú khi đóng phản ánh",
                                lambda note: submit_incident_close(item, note),
                            )

                        def submit_incident_close(item: dict, note: str) -> None:
                            get_api().request(
                                f'/incidents/{item["id"]}/close',
                                "POST",
                                {"note": note},
                            )
                            ui.notify("Đã đóng phản ánh.", type="positive")
                            ui.navigate.reload()

                        ui.button("Đóng phản ánh", icon="check", on_click=close_incident).props("outline no-caps")
                    elif role in {"ADMIN", "MANAGER"} and incident.get("status") in next_states:
                        target, label = next_states[incident["status"]]

                        def transition(item: dict = incident, to_status: str = target, action_label: str = label) -> None:
                            def submit(note: str) -> None:
                                get_api().request(
                                    f'/incidents/{item["id"]}/transition',
                                    "POST",
                                    {"to_status": to_status, "note": note},
                                )
                                ui.notify(f"Đã cập nhật sự cố: {action_label}.", type="positive")
                                ui.navigate.reload()

                            reason_dialog("Ghi chú xử lý sự cố", submit)

                        ui.button(label, icon="task_alt", on_click=transition).props("unelevated no-caps")
            update_incident_pagination = pagination_controls(
                lambda page: ui.navigate.to(f"/incidents?{urlencode({'incident_page': page})}")
            )
            update_incident_pagination(incident_page, incident_total)
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/announcements", title="Thông báo - Ký túc xá")
def announcements_page(notice_page: int = 1) -> None:
    if not protect_page():
        return
    shell("Thông báo")
    with ui.element("div").classes("nice-page"):
        try:
            rows, notice_page, notice_total = load_page(
                get_api(), "/announcements", max(1, notice_page)
            )
            student = current_user().get("role") == "STUDENT"
            if not student:
                def create_notice() -> None:
                    def submit(values: dict) -> None:
                        get_api().request("/announcements", "POST", values)
                        ui.notify("Đã tạo bản nháp thông báo.", type="positive")
                        ui.navigate.reload()

                    open_form_dialog(
                        "Tạo thông báo",
                        [
                            {"name": "title", "label": "Tiêu đề"},
                            {"name": "body", "label": "Nội dung", "kind": "textarea"},
                        ],
                        submit,
                        submit_label="Tạo bản nháp",
                    )

                ui.button("Tạo thông báo", icon="add", on_click=create_notice).props("unelevated no-caps")
            if not rows:
                with ui.card().classes("nice-card w-full"):
                    ui.label("Chưa có thông báo.").classes("nice-muted")
            for item in rows:
                with ui.card().classes("nice-card w-full q-mb-md"):
                    ui.label(item.get("title", "Thông báo")).classes("nice-title text-lg")
                    ui.label(item.get("body", "")).classes("nice-muted q-mt-sm")
                    ui.label(f'Trạng thái: {display_value(item.get("status", ""))}').classes("nice-muted")
                    if student and not item.get("is_read"):
                        def mark_read(notice: dict = item) -> None:
                            get_api().request(
                                f'/announcements/{notice["id"]}/read',
                                "POST",
                                {},
                            )
                            ui.notify("Đã đánh dấu đã đọc.", type="positive")
                            ui.navigate.reload()

                        ui.button("Đánh dấu đã đọc", icon="done", on_click=mark_read).props("outline no-caps")
                    elif not student and item.get("status") == "DRAFT":
                        def publish(notice: dict = item) -> None:
                            get_api().request(
                                f'/announcements/{notice["id"]}/publish',
                                "POST",
                                {},
                            )
                            ui.notify("Đã công bố thông báo.", type="positive")
                            ui.navigate.reload()

                        ui.button("Công bố", icon="campaign", on_click=publish).props("unelevated no-caps")
                    if not student and item.get("status") != "ARCHIVED":
                        def archive(notice: dict = item) -> None:
                            get_api().request(
                                f'/announcements/{notice["id"]}/archive',
                                "POST",
                                {},
                            )
                            ui.notify("Đã lưu trữ thông báo.", type="positive")
                            ui.navigate.reload()

                        ui.button("Lưu trữ", icon="archive", on_click=archive).props("flat no-caps")
            update_notice_pagination = pagination_controls(
                lambda page: ui.navigate.to(f"/announcements?{urlencode({'notice_page': page})}")
            )
            update_notice_pagination(notice_page, notice_total)
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/profile", title="Hồ sơ - Ký túc xá")
def profile_page() -> None:
    if not protect_page():
        return
    shell("Hồ sơ sinh viên")
    with ui.element("div").classes("nice-page"):
        try:
            data = get_api().request("/students/me")
            student = data.get("student", {})
            with ui.card().classes("nice-card w-full q-pa-lg"):
                ui.label(student.get("full_name", "")).classes("nice-title text-2xl")
                for label, key in [
                    ("Mã sinh viên", "student_code"),
                    ("CCCD", "cccd"),
                    ("Ngày sinh", "date_of_birth"),
                    ("Giới tính", "gender"),
                    ("Khoa", "faculty"),
                    ("Lớp", "class_name"),
                    ("Khóa học", "academic_year"),
                ]:
                    value = student.get(key) or "—"
                    ui.label(f"{label}: {display_value(value) if key == 'gender' else value}").classes("nice-muted")
                phone_number = ui.input(
                    "Số điện thoại", value=student.get("phone_number") or ""
                ).props("outlined type=tel").classes("w-full q-mt-md")
                address = ui.textarea(
                    "Địa chỉ", value=student.get("address") or ""
                ).props("outlined").classes("w-full")
                status = ui.label("").classes("nice-muted")

                def save_profile() -> None:
                    status.text = ""
                    try:
                        result = get_api().request(
                            "/students/me",
                            "PATCH",
                            {
                                "phone_number": phone_number.value.strip(),
                                "address": address.value.strip(),
                                "expected_version": student.get("version_id", 1),
                            },
                        )
                        student["version_id"] = result["student"]["version_id"]
                        status.text = "Đã lưu thông tin liên hệ."
                        ui.notify(status.text, type="positive")
                    except (RuntimeError, KeyError) as error:
                        status.text = str(error)
                        status.classes("text-red-7")

                ui.button("Lưu thay đổi", icon="save", on_click=save_profile).props(
                    "unelevated no-caps"
                )
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/billing", title="Thu phí - Ký túc xá")
def billing_page() -> None:
    if not protect_page():
        return
    shell("Thu phí")
    with ui.element("div").classes("nice-page"):
        if current_user().get("role") not in {"ADMIN", "MANAGER"}:
            ui.label("Bạn không có quyền quản lý hóa đơn.").classes("text-red-7")
            return
        invoice_types = {
            "ROOM_RENT": "Tiền phòng",
            "WATER": "Nước",
            "FEE": "Phí",
            "ELECTRICITY": "Điện",
        }
        actions_area = ui.row().classes("w-full items-center")
        status_filter = ui.select(
            {
                "": "Tất cả trạng thái",
                "UNPAID": "Chưa thanh toán",
                "PAID": "Đã thanh toán",
                "OVERDUE": "Quá hạn",
                "VOID": "Đã vô hiệu",
            },
            label="Trạng thái hóa đơn",
            value="",
        ).props("outlined").classes("w-full")
        type_filter = ui.select(
            {"": "Tất cả loại", **invoice_types}, label="Loại hóa đơn", value=""
        ).props("outlined").classes("w-full")

        def reload_billing(page: int = 1) -> None:
            invoice_area.clear()
            query = {}
            if status_filter.value:
                query["status"] = status_filter.value
            if type_filter.value:
                query["type"] = type_filter.value
            path = f"/invoices?{urlencode(query)}" if query else "/invoices"
            try:
                items, page, total = load_page(get_api(), path, page)
                update_invoice_pagination(page, total)
            except RuntimeError as error:
                with invoice_area:
                    ui.label(f"Không thể tải hóa đơn: {error}").classes("text-red-7")
                return
            if not items:
                with invoice_area:
                    ui.label("Không có hóa đơn phù hợp.").classes("nice-muted")
            for invoice in items:
                with invoice_area, ui.card().classes("nice-card w-full q-mb-sm"):
                    ui.label(
                        f'{invoice_types.get(invoice.get("type"), invoice.get("type", ""))} · '
                        f'{display_value(invoice.get("status", ""))}'
                    ).classes("nice-title text-lg")
                    ui.label(f'Số tiền: {invoice.get("amount", "")} · Hạn: {invoice.get("due_at", "—")}')
                    ui.label(f'Kỳ: {invoice.get("period_start", "")} – {invoice.get("period_end", "")}')
                    if invoice.get("billing_month"):
                        ui.label(f'Tháng điện: {invoice["billing_month"]}')
                    if invoice.get("paid_at"):
                        ui.label(f'Đã thanh toán: {invoice["paid_at"]}').classes("nice-muted")
                    role = current_user().get("role")
                    can_manage = role in {"ADMIN", "MANAGER"}
                    if role == "MANAGER" and invoice.get("status") in {"UNPAID", "OVERDUE"}:
                        def record_payment(item: dict = invoice) -> None:
                            def submit(values: dict) -> None:
                                get_api().request(
                                    f'/invoices/{item["id"]}/record-payment',
                                    "POST",
                                    {
                                        "paid_at": datetime_to_utc(values["paid_at"]),
                                        "expected_version": item.get("version_id", 1),
                                    },
                                )
                                ui.notify("Đã ghi nhận thanh toán đủ.", type="positive")
                                ui.navigate.reload()

                            open_form_dialog(
                                "Ghi nhận thanh toán toàn phần",
                                [{"name": "paid_at", "label": "Ngày giờ thanh toán", "input_type": "datetime-local"}],
                                submit,
                                submit_label="Ghi nhận",
                            )

                        ui.button("Ghi nhận thanh toán", icon="payments", on_click=record_payment).props(
                            "unelevated no-caps"
                        )

                    if can_manage and invoice.get("status") in {"UNPAID", "OVERDUE"}:
                        def adjust_invoice(item: dict = invoice) -> None:
                            def submit(values: dict) -> None:
                                result = get_api().request(
                                    f'/invoices/{item["id"]}/adjust',
                                    "POST",
                                    values,
                                ).get("adjustment")
                                ui.notify(
                                    "Đã ghi nhận điều chỉnh."
                                    + (f' Mã: {result.get("id")}' if result else ""),
                                    type="positive",
                                )
                                ui.navigate.reload()

                            open_form_dialog(
                                "Điều chỉnh hóa đơn",
                                [
                                    {"name": "kind", "label": "Loại", "kind": "select", "options": {"CHARGE": "Thu thêm", "REFUND": "Hoàn tiền"}},
                                    {"name": "amount", "label": "Số tiền", "input_type": "number"},
                                    {"name": "reason", "label": "Lý do", "kind": "textarea"},
                                ],
                                submit,
                                submit_label="Ghi điều chỉnh",
                            )

                        def void_invoice(item: dict = invoice) -> None:
                            reason_dialog(
                                "Lý do vô hiệu hóa hóa đơn",
                                lambda reason: submit_void(item, reason),
                            )

                        def submit_void(item: dict, reason: str) -> None:
                            get_api().request(
                                f'/invoices/{item["id"]}/void',
                                "POST",
                                {"expected_version": item.get("version_id", 1), "reason": reason},
                            )
                            ui.notify("Đã vô hiệu hóa hóa đơn.", type="positive")
                            ui.navigate.reload()

                        ui.button("Điều chỉnh", icon="edit_note", on_click=adjust_invoice).props(
                            "outline no-caps"
                        )
                        ui.button("Vô hiệu hóa", icon="block", on_click=void_invoice).props(
                            "flat color=negative no-caps"
                        )
                    has_active_restrictions = (
                        role == "MANAGER"
                        and invoice.get("status") == "PAID"
                        and invoice.get("has_active_restriction") is True
                    )
                    if has_active_restrictions:
                        def release(item: dict = invoice) -> None:
                            reason_dialog(
                                "Lý do gỡ hạn chế đăng ký",
                                lambda reason: submit_release(item, reason),
                            )

                        def submit_release(item: dict, reason: str) -> None:
                            get_api().request(
                                f'/invoices/{item["id"]}/release-restrictions',
                                "POST",
                                {"reason": reason},
                            )
                            ui.notify("Đã xác nhận gỡ hạn chế.", type="positive")
                            ui.navigate.reload()

                        ui.button("Gỡ hạn chế", icon="lock_open", on_click=release).props("outline no-caps")

        if current_user().get("role") in {"ADMIN", "MANAGER"}:
            student_field = {
                "name": "student_id", "label": "Sinh viên", "kind": "remote_select",
                "path": "/students", "searchable": True,
                "format": lambda item: f'{item.get("student_code", "")} – {item.get("full_name", "")}',
            }
            contract_field = {
                "name": "contract_id", "label": "Hợp đồng", "kind": "remote_select",
                "path": "/contracts",
                "format": lambda item: f'{display_value(item.get("status", ""))} · {item.get("student_id", "")}',
            }
            room_field = {
                "name": "room_id", "label": "Phòng", "kind": "remote_select",
                "path": "/rooms", "searchable": True,
                "format": lambda item: (
                    f'{item.get("zone_code", "")} / {item.get("floor_code", "")} / '
                    f'{item.get("code", "")} · {display_value(item.get("availability_status", ""))}'
                ),
            }
            period_field = {
                "name": "stay_period_id", "label": "Kỳ nội trú", "kind": "remote_select",
                "path": "/periods", "searchable": True,
                "format": lambda item: item.get("name", ""),
            }
            def create_invoice() -> None:
                def submit(values: dict) -> None:
                    values["contract_id"] = values["contract_id"] or None
                    values["student_id"] = values["student_id"] or None
                    values["amount"] = str(values["amount"])
                    values["due_at"] = datetime_to_utc(values["due_at"])
                    get_api().request("/invoices", "POST", values)
                    ui.notify("Đã tạo hóa đơn.", type="positive")
                    ui.navigate.reload()

                open_form_dialog(
                    "Tạo hóa đơn thủ công",
                    [
                        {"name": "type", "label": "Loại hóa đơn", "kind": "select", "options": {"ROOM_RENT": "Tiền phòng", "WATER": "Nước", "FEE": "Phí"}},
                        student_field,
                        {**contract_field, "required": False, "clearable": True},
                        {"name": "period_start", "label": "Từ ngày", "input_type": "date"},
                        {"name": "period_end", "label": "Đến ngày", "input_type": "date"},
                        {"name": "amount", "label": "Số tiền", "input_type": "number"},
                        {"name": "due_at", "label": "Hạn thanh toán", "input_type": "datetime-local"},
                        {"name": "reason", "label": "Lý do", "kind": "textarea"},
                    ],
                    submit,
                    submit_label="Tạo hóa đơn",
                )

            with actions_area:
                ui.button("Tạo hóa đơn", icon="add", on_click=create_invoice).props("outline no-caps")

            def record_meter() -> None:
                def submit(values: dict) -> None:
                    room_id = values.pop("room_id")
                    values["start_kwh"] = int(values["start_kwh"])
                    values["end_kwh"] = int(values["end_kwh"])
                    values["due_at"] = datetime_to_utc(values["due_at"])
                    result = get_api().request(
                        f"/rooms/{room_id}/meter-readings", "POST", values
                    )
                    ui.notify(
                        f'Hóa đơn điện đã được lập: {result.get("invoice", {}).get("amount", "")}.',
                        type="positive",
                    )
                    ui.navigate.reload()

                open_form_dialog(
                    "Ghi chỉ số công tơ và lập hóa đơn",
                    [
                        room_field,
                        period_field,
                        {"name": "billing_month", "label": "Tháng tính phí (ngày đầu tháng)", "input_type": "date"},
                        {"name": "start_kwh", "label": "Chỉ số đầu", "input_type": "number"},
                        {"name": "end_kwh", "label": "Chỉ số cuối", "input_type": "number"},
                        {"name": "due_at", "label": "Hạn thanh toán", "input_type": "datetime-local"},
                    ],
                    submit,
                    submit_label="Ghi chỉ số",
                )

            with actions_area:
                ui.button("Ghi chỉ số điện", icon="electric_meter", on_click=record_meter).props("outline no-caps")

            def create_contract_adjustment() -> None:
                def submit(values: dict) -> None:
                    contract_id = values.pop("contract_id")
                    result = get_api().request(
                        f"/contracts/{contract_id}/financial-adjustments",
                        "POST",
                        values,
                    ).get("adjustment")
                    adjustment_code = f' Mã: {result["id"]}.' if result and result.get("id") else ""
                    ui.notify(f"Đã ghi nhận điều chỉnh.{adjustment_code}", type="positive")
                    if result and result.get("id"):
                        adjustment_id.value = result["id"]

                open_form_dialog(
                    "Ghi nhận khoản thu thêm/hoàn",
                    [
                        contract_field,
                        {"name": "kind", "label": "Loại", "kind": "select", "options": {"CHARGE": "Thu thêm", "REFUND": "Hoàn tiền"}},
                        {"name": "amount", "label": "Số tiền", "input_type": "number"},
                        {"name": "reason", "label": "Lý do", "kind": "textarea"},
                    ],
                    submit,
                    submit_label="Ghi nhận",
                )

            with actions_area:
                ui.button("Thêm điều chỉnh", icon="add", on_click=create_contract_adjustment).props("outline no-caps")
            adjustment_id = ui.input("ID khoản điều chỉnh cần thanh toán").props("outlined").classes("w-full q-mt-md")
            settled_at = ui.input("Ngày giờ quyết toán").props("outlined type=datetime-local").classes("w-full")

            def settle_adjustment() -> None:
                if not adjustment_id.value or not adjustment_id.value.strip():
                    ui.notify("Nhập ID khoản điều chỉnh.", type="warning")
                    return
                try:
                    get_api().request(
                        f"/financial-adjustments/{adjustment_id.value.strip()}/settle",
                        "POST",
                        {"settled_at": datetime_to_utc(settled_at.value)},
                    )
                    ui.notify("Đã quyết toán khoản điều chỉnh.", type="positive")
                    adjustment_id.value = ""
                except (RuntimeError, ValueError) as error:
                    ui.notify(str(error), type="negative")

            if current_user().get("role") == "MANAGER":
                ui.button("Quyết toán khoản điều chỉnh", icon="task_alt", on_click=settle_adjustment).props(
                    "outline no-caps"
                )
            ui.label("Lịch sử chỉ số điện").classes("nice-title text-xl q-mt-lg")
            selected_room = remote_select(room_field)
            meter_area = ui.column().classes("w-full")

            def load_meter_history(page: int = 1) -> None:
                meter_area.clear()
                if not selected_room.value:
                    with meter_area:
                        ui.label("Chưa có phòng để tra cứu.").classes("nice-muted")
                    return
                try:
                    readings, page, total = load_page(
                        get_api(), f"/rooms/{selected_room.value}/meter-readings", page
                    )
                    update_meter_pagination(page, total)
                    with meter_area:
                        if not readings:
                            ui.label("Chưa có chỉ số công tơ.").classes("nice-muted")
                        for reading in readings:
                            ui.label(
                                f'{reading.get("billing_month", "")} · {reading.get("start_kwh", "")} → '
                                f'{reading.get("end_kwh", "")} kWh · {reading.get("unit_price", "")}/kWh'
                            )
                except RuntimeError as error:
                    with meter_area:
                        ui.label(f"Không thể tải lịch sử công tơ: {error}").classes("text-red-7")

            ui.button("Xem lịch sử công tơ", icon="history", on_click=lambda: load_meter_history()).props("outline no-caps")
            update_meter_pagination = pagination_controls(load_meter_history)

        ui.label("Danh sách hóa đơn").classes("nice-title text-xl q-mt-lg")
        with ui.row().classes("items-center"):
            ui.button("Lọc", icon="filter_alt", on_click=lambda: reload_billing()).props("outline no-caps")
            ui.button("Làm mới", icon="refresh", on_click=lambda: reload_billing()).props("flat no-caps")
        invoice_area = ui.column().classes("w-full")
        update_invoice_pagination = pagination_controls(reload_billing)
        reload_billing()


@ui.page("/invoices", title="Hóa đơn - Ký túc xá")
def invoices_page() -> None:
    if not protect_page():
        return
    shell("Hóa đơn")
    with ui.element("div").classes("nice-page"):
        try:
            invoice_area = ui.column().classes("w-full")

            def load_invoices(page: int = 1) -> None:
                invoice_area.clear()
                try:
                    invoices, page, total = load_page(get_api(), "/invoices", page)
                    update_invoice_pagination(page, total)
                except RuntimeError as error:
                    with invoice_area:
                        ui.label(f"Không thể tải hóa đơn: {error}").classes("text-red-7")
                    return
                with invoice_area:
                    if not invoices:
                        ui.label("Chưa có hóa đơn.").classes("nice-muted")
                    for invoice in invoices:
                        with ui.card().classes("nice-card w-full q-mb-sm"):
                            ui.label(f'{display_value(invoice.get("type", ""))} · {display_value(invoice.get("status", ""))}').classes("nice-title")
                            ui.label(f'Số tiền: {invoice.get("amount", "")} · Hạn thanh toán: {invoice.get("due_at", "—")}')
                            ui.label(
                                f'Kỳ: {invoice.get("period_start", "")} – {invoice.get("period_end", "")}'
                            ).classes("nice-muted")
                            ui.label(
                                f'Ngày thanh toán: {invoice.get("paid_at") or "Chưa ghi nhận"}'
                            ).classes("nice-muted")

            update_invoice_pagination = pagination_controls(load_invoices)
            load_invoices()
            ui.label("Hạn chế đăng ký").classes("nice-title text-xl q-mt-lg")
            restriction_area = ui.column().classes("w-full")

            def load_restrictions(page: int = 1) -> None:
                restriction_area.clear()
                try:
                    restrictions, page, total = load_page(get_api(), "/restrictions", page)
                    update_restriction_pagination(page, total)
                except RuntimeError as error:
                    with restriction_area:
                        ui.label(f"Không thể tải hạn chế: {error}").classes("text-red-7")
                    return
                with restriction_area:
                    if not restrictions:
                        ui.label("Không có hạn chế đăng ký.").classes("nice-muted")
                    for restriction in restrictions:
                        ui.label(
                            f'{display_value(restriction.get("status", ""))} · '
                            f'Hóa đơn: {restriction.get("source_invoice_id", "")}'
                        )

            update_restriction_pagination = pagination_controls(load_restrictions)
            load_restrictions()
        except (RuntimeError, AttributeError) as error:
            ui.notify(str(error), type="negative")


@ui.page("/facilities", title="Cơ sở vật chất - Ký túc xá")
def facilities_page() -> None:
    if not protect_page():
        return
    shell("Cơ sở vật chất")
    with ui.element("div").classes("nice-page"):
        if current_user().get("role") not in {"ADMIN", "MANAGER"}:
            ui.label("Bạn không có quyền quản lý cơ sở vật chất.").classes("text-red-7")
            return
        actions_area = ui.row().classes("w-full items-center")

        def refresh() -> None:
            ui.navigate.reload()

        def zone_fields(zone: dict | None = None) -> list[dict]:
            zone = zone or {}
            return [
                {"name": "code", "label": "Mã khu", "value": zone.get("code", "")},
                {"name": "name", "label": "Tên khu", "value": zone.get("name", "")},
                {
                    "name": "gender_designation",
                    "label": "Phân khu giới tính",
                    "kind": "select",
                    "options": {"": "Không chỉ định", "MALE": "Nam", "FEMALE": "Nữ"},
                    "value": zone.get("gender_designation") or "",
                    "required": False,
                },
                {
                    "name": "status",
                    "label": "Trạng thái",
                    "kind": "select",
                    "options": {"ACTIVE": "Hoạt động", "INACTIVE": "Ngừng hoạt động"},
                    "value": zone.get("status", "ACTIVE"),
                },
            ]

        def floor_fields(floor: dict | None = None) -> list[dict]:
            floor = floor or {}
            return [
                {
                    "name": "zone_id",
                    "label": "Khu",
                    "kind": "remote_select",
                    "path": "/zones",
                    "searchable": True,
                    "format": lambda item: f'{item.get("code", "")} – {item.get("name", "")}',
                    "value": floor.get("zone_id"),
                },
                {"name": "code", "label": "Mã tầng", "value": floor.get("code", "")},
                {"name": "name", "label": "Tên tầng", "value": floor.get("name", "")},
                {
                    "name": "gender_designation",
                    "label": "Phân khu giới tính",
                    "kind": "select",
                    "options": {"": "Không chỉ định", "MALE": "Nam", "FEMALE": "Nữ"},
                    "value": floor.get("gender_designation") or "",
                    "required": False,
                },
                {
                    "name": "status",
                    "label": "Trạng thái",
                    "kind": "select",
                    "options": {"ACTIVE": "Hoạt động", "INACTIVE": "Ngừng hoạt động"},
                    "value": floor.get("status", "ACTIVE"),
                },
            ]

        def room_fields(room: dict | None = None) -> list[dict]:
            room = room or {}
            return [
                {
                    "name": "floor_id",
                    "label": "Tầng",
                    "kind": "remote_select",
                    "path": "/floors",
                    "searchable": True,
                    "format": lambda item: f'{item.get("zone_code", item.get("zone_id", ""))} / {item.get("code", "")}',
                    "value": room.get("floor_id"),
                },
                {"name": "code", "label": "Mã phòng", "value": room.get("code", "")},
                {
                    "name": "capacity",
                    "label": "Sức chứa",
                    "kind": "select",
                    "options": {"4": "4 người", "6": "6 người", "8": "8 người"},
                    "value": str(room.get("capacity", 4)),
                },
                {
                    "name": "gender_designation",
                    "label": "Phân khu giới tính",
                    "kind": "select",
                    "options": {"": "Không chỉ định", "MALE": "Nam", "FEMALE": "Nữ"},
                    "value": room.get("gender_designation") or "",
                    "required": False,
                },
                {
                    "name": "operational_status",
                    "label": "Trạng thái vận hành",
                    "kind": "select",
                    "options": {
                        "ACTIVE": "Hoạt động",
                        "MAINTENANCE": "Bảo trì",
                        "INACTIVE": "Ngừng hoạt động",
                    },
                    "value": room.get("operational_status", "ACTIVE"),
                },
            ]

        def create_zone() -> None:
            def submit(values: dict) -> None:
                get_api().request("/zones", "POST", values)
                ui.notify("Đã tạo khu.", type="positive")
                refresh()

            open_form_dialog("Thêm khu", zone_fields(), submit)

        def edit_zone(zone: dict) -> None:
            fields = zone_fields(zone) + [
                {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"}
            ]

            def submit(values: dict) -> None:
                get_api().request(f'/zones/{zone["id"]}', "PATCH", values)
                ui.notify("Đã cập nhật khu.", type="positive")
                refresh()

            open_form_dialog("Chỉnh sửa khu", fields, submit)

        def delete_zone(zone: dict) -> None:
            def submit(reason: str) -> None:
                get_api().request(f'/zones/{zone["id"]}', "DELETE", {"reason": reason})
                ui.notify("Đã xóa mềm khu.", type="positive")
                refresh()

            reason_dialog("Xóa mềm khu", submit)

        def create_floor() -> None:
            def submit(values: dict) -> None:
                zone_id = values.pop("zone_id")
                get_api().request(f"/zones/{zone_id}/floors", "POST", values)
                ui.notify("Đã tạo tầng.", type="positive")
                refresh()

            open_form_dialog("Thêm tầng", floor_fields(), submit)

        def edit_floor(floor: dict) -> None:
            fields = floor_fields(floor)[1:] + [
                {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"}
            ]

            def submit(values: dict) -> None:
                get_api().request(f'/floors/{floor["id"]}', "PATCH", values)
                ui.notify("Đã cập nhật tầng.", type="positive")
                refresh()

            open_form_dialog("Chỉnh sửa tầng", fields, submit)

        def delete_floor(floor: dict) -> None:
            def submit(reason: str) -> None:
                get_api().request(f'/floors/{floor["id"]}', "DELETE", {"reason": reason})
                ui.notify("Đã xóa mềm tầng.", type="positive")
                refresh()

            reason_dialog("Xóa mềm tầng", submit)

        def create_room() -> None:
            def submit(values: dict) -> None:
                floor_id = values.pop("floor_id")
                values["capacity"] = int(values["capacity"])
                get_api().request(f"/floors/{floor_id}/rooms", "POST", values)
                ui.notify("Đã tạo phòng.", type="positive")
                refresh()

            open_form_dialog("Thêm phòng", room_fields(), submit)

        def edit_room(room: dict) -> None:
            fields = room_fields(room)[1:] + [
                {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"}
            ]

            def submit(values: dict) -> None:
                values["capacity"] = int(values["capacity"])
                values["expected_version"] = room.get("version_id", 1)
                get_api().request(f'/rooms/{room["id"]}', "PATCH", values)
                ui.notify("Đã cập nhật phòng.", type="positive")
                refresh()

            open_form_dialog("Chỉnh sửa phòng", fields, submit)

        def delete_room(room: dict) -> None:
            def submit(reason: str) -> None:
                get_api().request(
                    f'/rooms/{room["id"]}',
                    "DELETE",
                    {"reason": reason, "expected_version": room.get("version_id", 1)},
                )
                ui.notify("Đã xóa mềm phòng.", type="positive")
                refresh()

            reason_dialog("Xóa mềm phòng", submit)

        with actions_area:
            ui.button("Thêm khu", icon="add", on_click=create_zone).props("unelevated no-caps")
            ui.button("Thêm tầng", icon="add", on_click=create_floor).props("unelevated no-caps")
            ui.button("Thêm phòng", icon="add", on_click=create_room).props("unelevated no-caps")
        def facility_table(title: str, path: str, columns: list[dict], on_edit, on_delete, transform) -> None:
            ui.label(title).classes("nice-title text-xl q-mt-md")
            search = ui.input(f"Tìm {title.lower()}").props("outlined").classes("w-full")
            table = crud_table([], columns, on_edit, on_delete).props("hide-pagination")

            def load(page: int = 1) -> None:
                query = (search.value or "").strip()
                target = f"{path}?{urlencode({'search': query})}" if query else path
                try:
                    items, page, total = load_page(get_api(), target, page)
                    table.rows = [transform(item) for item in items]
                    table.update()
                    update_pagination(page, total)
                except RuntimeError as error:
                    notify_error(error)

            ui.button("Tìm kiếm", icon="search", on_click=lambda: load()).props("outline no-caps")
            update_pagination = pagination_controls(load)
            load()

        facility_table(
            "Khu",
            "/zones",
            [
                {"name": "code", "label": "Mã khu", "field": "code"},
                {"name": "name", "label": "Tên khu", "field": "name"},
                {"name": "gender_designation", "label": "Phân khu", "field": "gender_designation"},
                {"name": "status", "label": "Trạng thái", "field": "status"},
            ],
            edit_zone,
            delete_zone,
            lambda item: item,
        )

        facility_table(
            "Tầng",
            "/floors",
            [
                {"name": "code", "label": "Mã tầng", "field": "code"},
                {"name": "name", "label": "Tên tầng", "field": "name"},
                {"name": "zone_label", "label": "Khu", "field": "zone_label"},
                {"name": "gender_designation", "label": "Phân khu", "field": "gender_designation"},
                {"name": "status", "label": "Trạng thái", "field": "status"},
            ],
            edit_floor,
            delete_floor,
            lambda item: {
                **item,
                "zone_label": f'{item.get("zone_code", item.get("zone_id", ""))} – {item.get("zone_name", "")}',
            },
        )

        facility_table(
            "Phòng",
            "/rooms",
            [
                {"name": "code", "label": "Mã phòng", "field": "code"},
                {"name": "floor_name", "label": "Tầng", "field": "floor_name"},
                {"name": "occupancy", "label": "Đang ở", "field": "occupancy"},
                {"name": "capacity", "label": "Sức chứa", "field": "capacity"},
                {"name": "availability_status", "label": "Trạng thái", "field": "availability_status"},
            ],
            edit_room,
            delete_room,
            lambda item: {
                **item,
                "floor_name": f'{item.get("zone_code", "")} / {item.get("floor_code", item.get("floor_id", ""))}',
            },
        )


@ui.page("/periods", title="Kỳ nội trú - Ký túc xá")
def periods_page() -> None:
    if not protect_page():
        return
    shell("Kỳ nội trú")
    with ui.element("div").classes("nice-page"):
        if current_user().get("role") not in {"ADMIN", "MANAGER"}:
            ui.label("Bạn không có quyền quản lý kỳ nội trú.").classes("text-red-7")
            return
        statuses = {"DRAFT": "Nháp", "OPEN": "Mở đăng ký", "CLOSED": "Đã đóng"}
        search = ui.input("Tìm kỳ nội trú").props("outlined").classes("w-full")
        status_filter = ui.select(
            {"": "Tất cả trạng thái", **statuses}, label="Trạng thái", value=""
        ).props("outlined").classes("w-full")
        actions_area = ui.row().classes("w-full items-center")
        periods_area = ui.column().classes("w-full")

        def period_fields(period: dict | None = None) -> list[dict]:
            period = period or {}
            return [
                {"name": "name", "label": "Tên kỳ", "value": period.get("name", "")},
                {"name": "starts_on", "label": "Ngày bắt đầu", "input_type": "date", "value": period.get("starts_on", "")},
                {"name": "ends_on", "label": "Ngày kết thúc", "input_type": "date", "value": period.get("ends_on", "")},
                {"name": "room_total_price", "label": "Tổng giá phòng mỗi kỳ", "input_type": "number", "value": period.get("room_total_price", "")},
                {"name": "water_fee_per_student", "label": "Phí nước mỗi sinh viên", "input_type": "number", "value": period.get("water_fee_per_student", "")},
                {"name": "status", "label": "Trạng thái", "kind": "select", "options": statuses, "value": period.get("status", "DRAFT")},
            ]

        def tariff_history(period: dict, on_add) -> None:
            with ui.expansion("Lịch sử đơn giá điện") as expansion:
                area = ui.column().classes("w-full")
                ui.button("Thêm đơn giá", icon="add", on_click=on_add).props("outline no-caps")

                def load_tariffs(page: int = 1) -> None:
                    area.clear()
                    try:
                        tariffs, page, total = load_page(
                            get_api(), f'/periods/{period["id"]}/tariffs', page
                        )
                        update_tariff_pagination(page, total)
                        with area:
                            if not tariffs:
                                ui.label("Chưa có đơn giá điện.").classes("nice-muted")
                            for tariff in tariffs:
                                ui.label(
                                    f'{tariff.get("effective_month", "")} · {tariff.get("unit_price", "")}/kWh'
                                )
                    except RuntimeError as error:
                        with area:
                            ui.label(f"Không thể tải đơn giá: {error}").classes("text-red-7")

                update_tariff_pagination = pagination_controls(load_tariffs)
            expansion.on_value_change(lambda event: load_tariffs() if event.value else None)

        def load_periods(page: int = 1) -> None:
            periods_area.clear()
            query = {}
            if (search.value or "").strip():
                query["search"] = search.value.strip()
            if status_filter.value:
                query["status"] = status_filter.value
            path = f"/periods?{urlencode(query)}" if query else "/periods"
            try:
                periods, page, total = load_page(get_api(), path, page)
                update_period_pagination(page, total)
            except RuntimeError as error:
                with periods_area:
                    ui.label(f"Không thể tải kỳ nội trú: {error}").classes("text-red-7")
                return
            if not periods:
                with periods_area:
                    ui.label("Không có kỳ nội trú phù hợp.").classes("nice-muted")
            for period in periods:
                with periods_area, ui.card().classes("nice-card w-full q-mb-md"):
                    ui.label(period.get("name", "")).classes("nice-title text-lg")
                    ui.label(
                        f'{period.get("starts_on", "")} – {period.get("ends_on", "")} · '
                        f'{statuses.get(period.get("status"), period.get("status", ""))}'
                    )
                    ui.label(
                        f'Phòng/kỳ: {period.get("room_total_price", "—")} · '
                        f'Nước/sinh viên: {period.get("water_fee_per_student", "—")}'
                    ).classes("nice-muted")

                    def edit(item: dict = period) -> None:
                        fields = period_fields(item) + [
                            {"name": "reason", "label": "Lý do thay đổi", "kind": "textarea"}
                        ]

                        def submit(values: dict) -> None:
                            get_api().request(f'/periods/{item["id"]}', "PATCH", values)
                            ui.notify("Đã cập nhật kỳ nội trú.", type="positive")
                            ui.navigate.reload()

                        open_form_dialog("Chỉnh sửa kỳ nội trú", fields, submit)

                    def add_tariff(item: dict = period) -> None:
                        fields = [
                            {"name": "effective_month", "label": "Tháng hiệu lực (ngày đầu tháng)", "input_type": "date"},
                            {"name": "unit_price", "label": "Đơn giá điện/kWh", "input_type": "number"},
                        ]

                        def submit(values: dict) -> None:
                            get_api().request(f'/periods/{item["id"]}/tariffs', "POST", values)
                            ui.notify("Đã thêm đơn giá điện.", type="positive")
                            ui.navigate.reload()

                        open_form_dialog("Thêm đơn giá điện", fields, submit)

                    ui.button("Chỉnh sửa kỳ", icon="edit", on_click=edit).props("outline no-caps")
                    tariff_history(period, add_tariff)

        def create_period() -> None:
            def submit(values: dict) -> None:
                get_api().request("/periods", "POST", values)
                ui.notify("Đã tạo kỳ nội trú.", type="positive")
                ui.navigate.reload()

            open_form_dialog("Tạo kỳ nội trú", period_fields(), submit, submit_label="Tạo kỳ")

        with actions_area:
            ui.button("Tìm kiếm", icon="search", on_click=lambda: load_periods()).props("outline no-caps")
            ui.button("Thêm kỳ", icon="add", on_click=create_period).props("unelevated no-caps")
        update_period_pagination = pagination_controls(load_periods)
        load_periods()


register_admin_pages(
    protect_page=protect_page,
    shell=shell,
    get_api=get_api,
    current_user=current_user,
    load_page=load_page,
    load_page_data=load_page_data,
    pagination_controls=pagination_controls,
    reason_dialog=reason_dialog,
    display_value=display_value,
)

if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host="127.0.0.1",
        port=int(os.getenv("NICEGUI_PORT", "8080")),
        title="Ký túc xá",
        language="vi",
        storage_secret=os.getenv("NICEGUI_STORAGE_SECRET", "local-dormitory-development-secret"),
        reload=False,
        show=False,
    )
