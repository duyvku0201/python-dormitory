from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request

from nicegui import app, context, ui

if __package__:
    from .nicegui_admin_pages import register_admin_pages
else:
    from nicegui_admin_pages import register_admin_pages


API_BASE = os.getenv("DORMITORY_API_BASE", "http://127.0.0.1:5000/api/v1")
api_sessions: dict[str, "ApiClient"] = {}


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
                message or f"Yêu cầu thất bại ({error.code}).",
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


def load_list(api: ApiClient, path: str) -> list[dict]:
    items = []
    page = 1
    while True:
        separator = "&" if "?" in path else "?"
        data = api.request(f"{path}{separator}{urlencode({'page': page, 'page_size': 100})}")
        batch, total = data.get("items"), data.get("total")
        if not isinstance(batch, list) or not isinstance(total, int) or total < 0:
            raise RuntimeError("Dữ liệu danh sách không hợp lệ.")
        if not batch and len(items) < total:
            raise RuntimeError("Không thể tải đầy đủ danh sách.")
        items.extend(batch)
        if len(items) >= total:
            return items
        page += 1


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
            if field.get("kind") == "select":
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
            ui.label("Dữ liệu đã thay đổi sau khi tải. Tải lại rồi kiểm tra trước khi thử lại.")
            with ui.row().classes("w-full justify-end q-mt-md"):
                ui.button("Đóng", on_click=dialog.close).props("flat no-caps")
                ui.button("Tải lại", on_click=ui.navigate.reload).props("unelevated no-caps")
        dialog.open()
        return
    ui.notify(str(error), type="negative")


def crud_table(rows: list[dict], columns: list[dict], on_edit, on_delete):
    table = ui.table(
        columns=columns + [{"name": "actions", "label": "Thao tác", "field": "id"}],
        rows=rows,
        row_key="id",
        pagination={"rowsPerPage": 15},
    ).props('flat no-data-label="Không có dữ liệu"').classes("nice-card w-full")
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


@ui.page("/dashboard", title="Dashboard - Ký túc xá")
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
                            count = len(get_api().request(special_path).get("items", []))
                        else:
                            count = len(load_list(get_api(), path))
                        metric_card(label, str(count))
                return
            with ui.row().classes("w-full items-end q-mb-md"):
                date_from = ui.input("Tổng thu từ ngày").props("outlined type=date").classes("w-full")
                date_to = ui.input("Đến ngày").props("outlined type=date").classes("w-full")
                summary_area = ui.column().classes("w-full")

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
                                        f'{status}: {bucket.get("count", 0)} hóa đơn · '
                                        f'{bucket.get("amount", 0)}'
                                    ).classes("q-mt-sm")

                ui.button("Áp dụng ngày", icon="filter_alt", on_click=load_summary).props("outline no-caps")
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
            try:
                records = load_list(get_api(), "/students")
            except RuntimeError as error:
                ui.notify(str(error), type="negative")
                return
            accounts = {
                item["user_id"]: f'{item.get("student_code", "")} – {item.get("full_name", "")}'
                for item in records
                if item.get("user_id")
            }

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
                    {"name": "user_id", "label": "Sinh viên", "kind": "select", "options": accounts},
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

        ui.button(
            "Tìm kiếm", icon="search", on_click=lambda: load_students(1)
        ).props("unelevated no-caps").classes("q-mt-sm")
        with ui.row().classes("items-center q-mt-sm"):
            previous_button = ui.button("Trước", on_click=previous_page).props("outline no-caps")
            page_summary = ui.label().classes("nice-muted")
            next_button = ui.button("Tiếp", on_click=next_page).props("outline no-caps")
        if current_user().get("role") in {"ADMIN", "MANAGER"}:
            ui.button("Thêm sinh viên", icon="add", on_click=create_student).props("unelevated no-caps").classes("q-mt-md")
        if current_user().get("role") == "ADMIN":
            ui.button("Quản lý vai trò", icon="manage_accounts", on_click=manage_roles).props(
                "outline no-caps"
            ).classes("q-mt-md")
        previous_button.disable()
        next_button.disable()
        table.on("edit", lambda event: edit_student(event.args))
        table.on("delete", lambda event: delete_student(event.args))
        load_students()


@ui.page("/applications", title="Đơn đăng ký - Ký túc xá")
def applications_page() -> None:
    if not protect_page():
        return
    shell("Đơn đăng ký nội trú")
    with ui.element("div").classes("nice-page"):
        role = current_user().get("role")
        try:
            api = get_api()
            applications = load_list(api, "/applications")
            if role == "STUDENT":
                periods = load_list(api, "/periods/registration-open")
                restrictions = api.request("/restrictions?status=ACTIVE").get("items", [])
                active_periods = {
                    item.get("stay_period_id")
                    for item in applications
                    if item.get("status") in {"PENDING", "UNDER_REVIEW", "APPROVED"}
                }
                available_periods = {
                    item["id"]: f'{item.get("name", "")} ({item.get("starts_on", "")} – {item.get("ends_on", "")})'
                    for item in periods
                    if item.get("id") not in active_periods
                }
                restricted = bool(restrictions)
                ui.label("Gửi đơn nội trú").classes("nice-title text-xl")
                if restricted:
                    ui.label("Tài khoản đang bị hạn chế đăng ký do công nợ.").classes("text-red-7")
                elif not available_periods:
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
                                "kind": "select",
                                "options": available_periods,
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
                period_names = {item["id"]: item.get("name", "") for item in periods}
                for application in applications:
                    with ui.card().classes("nice-card w-full q-mb-sm"):
                        ui.label(period_names.get(application.get("stay_period_id"), "Kỳ nội trú")).classes("nice-title")
                        ui.label(
                            f'{application.get("status", "")} · Nguyện vọng: '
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
            application_area = ui.column().classes("w-full")

            def load_manager_applications() -> None:
                application_area.clear()
                path = "/applications"
                if filter_status.value:
                    path += f'?{urlencode({"status": filter_status.value})}'
                items = load_list(get_api(), path)
                if not items:
                    with application_area:
                        ui.label("Không có đơn phù hợp.").classes("nice-muted")
                    return
                for application in items:
                    with application_area:
                        with ui.card().classes("nice-card w-full q-mb-md"):
                            ui.label(f'Đơn {application.get("id", "")} · {application.get("status", "")}').classes("nice-title")
                            ui.label(f'Nguyện vọng sức chứa: {application.get("desired_capacity", "—")} người')
                            student = get_api().request(
                                f'/students/{application["student_id"]}'
                            ).get("student", {})
                            ui.label(
                                f'Sinh viên: {student.get("student_code", "")} – '
                                f'{student.get("full_name", "")} · {student.get("gender", "")}'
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
                                options = get_api().request(
                                    f'/applications/{application["id"]}/room-options'
                                ).get("items", [])
                                if not options:
                                    ui.label("Không có phòng phù hợp; có thể từ chối kèm lý do.").classes("nice-muted")
                                else:
                                    room_choices = {
                                        room["id"]: (
                                            f'{room.get("zone_code", "")} / {room.get("floor_code", "")} / '
                                            f'{room.get("code", "")} · {room.get("occupancy", 0)}/'
                                            f'{room.get("capacity", 0)} · {room.get("effective_gender_designation") or "Không giới hạn"}'
                                        )
                                        for room in options
                                    }
                                    def approve(item: dict = application, choices: dict = room_choices) -> None:
                                        fields = [
                                            {"name": "room_id", "label": "Phòng đủ điều kiện", "kind": "select", "options": choices},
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

            ui.button("Lọc", icon="filter_alt", on_click=load_manager_applications).props("outline no-caps")
            load_manager_applications()
        except (RuntimeError, KeyError, TypeError) as error:
            ui.notify(f"Không thể tải đơn đăng ký: {error}", type="negative")


@ui.page("/contracts", title="Hợp đồng - Ký túc xá")
def contracts_page() -> None:
    if not protect_page():
        return
    shell("Hợp đồng")
    with ui.element("div").classes("nice-page"):
        try:
            api = get_api()
            role = current_user().get("role")
            contracts = load_list(api, "/contracts")
            if role == "STUDENT":
                if not contracts:
                    ui.label("Chưa có hợp đồng.").classes("nice-muted")
                for contract in contracts:
                    with ui.card().classes("nice-card w-full q-mb-md"):
                        room = contract.get("room") or {}
                        ui.label(f'Hợp đồng {contract.get("id", "")}').classes("nice-title text-lg")
                        ui.label(f'Trạng thái: {contract.get("status", "")}')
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
                        options = api.request(
                            f'/contracts/{contract["id"]}/transfer-room-options'
                        ).get("items", [])
                        if not options:
                            ui.label("Hiện không có phòng phù hợp để yêu cầu chuyển.").classes("nice-muted")
                            continue
                        room_choices = {
                            item["id"]: (
                                f'{item.get("zone", "")} / {item.get("floor", "")} / '
                                f'{item.get("code", "")} ({item.get("capacity", "")} người)'
                            )
                            for item in options
                        }

                        def request_transfer(item: dict = contract, choices: dict = room_choices) -> None:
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
                                    {"name": "target_room_id", "label": "Phòng muốn chuyển đến", "kind": "select", "options": choices},
                                    {"name": "reason", "label": "Lý do chuyển", "kind": "textarea"},
                                ],
                                submit,
                                submit_label="Gửi yêu cầu",
                            )

                        ui.button("Yêu cầu chuyển phòng", icon="swap_horiz", on_click=request_transfer).props(
                            "outline no-caps"
                        )
                return

            transfers = load_list(api, "/transfer-requests?status=PENDING")
            contracts_by_id = {item["id"]: item for item in contracts}
            ui.label("Yêu cầu chuyển phòng").classes("nice-title text-xl")
            if not transfers:
                ui.label("Không có yêu cầu đang chờ.").classes("nice-muted")
            for transfer in transfers:
                contract = contracts_by_id.get(transfer.get("contract_id"))
                with ui.card().classes("nice-card w-full q-mb-sm"):
                    ui.label(
                        f'Hợp đồng {transfer.get("contract_id", "")} · '
                        f'{transfer.get("from_room_id", "")} → {transfer.get("to_room_id", "")}'
                    ).classes("nice-title")
                    ui.label(f'Lý do sinh viên: {transfer.get("reason", "")}').classes("nice-muted")
                    if contract is None:
                        ui.label("Không tìm thấy hợp đồng; hãy tải lại dữ liệu.").classes("text-red-7")
                        continue

                    def decide_transfer(
                        action: str,
                        transfer_item: dict = transfer,
                        contract_item: dict = contract,
                    ) -> None:
                        def submit(reason: str) -> None:
                            result = api.request(
                                f'/transfer-requests/{transfer_item["id"]}/{action}',
                                "POST",
                                {
                                    "expected_version": contract_item.get("version_id", 1),
                                    "reason": reason,
                                },
                            )
                            adjustment = result.get("adjustment")
                            note = (
                                f' · Điều chỉnh: {adjustment.get("kind")} {adjustment.get("amount")}'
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
                        on_click=lambda item=transfer, target=contract: decide_transfer("approve", item, target),
                    ).props("unelevated no-caps")
                    ui.button(
                        "Từ chối",
                        icon="block",
                        on_click=lambda item=transfer, target=contract: decide_transfer("reject", item, target),
                    ).props("flat color=negative no-caps")

            ui.label("Hợp đồng").classes("nice-title text-xl q-mt-lg")
            if not contracts:
                ui.label("Không có hợp đồng.").classes("nice-muted")
            for contract in contracts:
                room = contract.get("room") or {}
                with ui.card().classes("nice-card w-full q-mb-md"):
                    ui.label(f'Hợp đồng {contract.get("id", "")} · {contract.get("status", "")}').classes("nice-title")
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
                                    + (f' Điều chỉnh: {adjustment.get("kind")} {adjustment.get("amount")}.'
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
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/incidents", title="Sự cố - Ký túc xá")
def incidents_page() -> None:
    if not protect_page():
        return
    shell("Sự cố")
    with ui.element("div").classes("nice-page"):
        try:
            role = current_user().get("role")
            incidents = load_list(get_api(), "/incidents")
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
                    ui.label(f'Sự cố · {incident.get("status", "")}').classes("nice-title text-lg")
                    ui.label(incident.get("description", ""))
                    with ui.expansion("Lịch sử xử lý"):
                        events = get_api().request(
                            f'/incidents/{incident["id"]}'
                        ).get("events", [])
                        if not events:
                            ui.label("Chưa có sự kiện.").classes("nice-muted")
                        for event in events:
                            ui.label(
                                f'{event.get("created_at", "")} · {event.get("to_status", "")} · '
                                f'{event.get("note") or "—"}'
                            )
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
        except RuntimeError as error:
            ui.notify(str(error), type="negative")


@ui.page("/announcements", title="Thông báo - Ký túc xá")
def announcements_page() -> None:
    if not protect_page():
        return
    shell("Thông báo")
    with ui.element("div").classes("nice-page"):
        try:
            data = get_api().request("/announcements")
            rows = data.get("items", []) if isinstance(data, dict) else []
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
                    ui.label(f'Trạng thái: {item.get("status", "")}').classes("nice-muted")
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
                    ui.label(f"{label}: {student.get(key) or '—'}").classes("nice-muted")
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
        try:
            api = get_api()
            rooms = load_list(api, "/rooms")
            periods = load_list(api, "/periods")
            students = load_list(api, "/students")
            contracts = load_list(api, "/contracts")
        except (RuntimeError, AttributeError) as error:
            ui.label(f"Không thể tải dữ liệu thu phí: {error}").classes("text-red-7")
            return

        invoice_types = {
            "ROOM_RENT": "Tiền phòng",
            "WATER": "Nước",
            "FEE": "Phí",
            "ELECTRICITY": "Điện",
        }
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
        invoice_area = ui.column().classes("w-full")

        def reload_billing() -> None:
            invoice_area.clear()
            query = {}
            if status_filter.value:
                query["status"] = status_filter.value
            if type_filter.value:
                query["type"] = type_filter.value
            path = f"/invoices?{urlencode(query)}" if query else "/invoices"
            items = load_list(get_api(), path)
            restrictions_now = get_api().request("/restrictions").get("items", [])
            if not items:
                with invoice_area:
                    ui.label("Không có hóa đơn phù hợp.").classes("nice-muted")
            for invoice in items:
                with invoice_area, ui.card().classes("nice-card w-full q-mb-sm"):
                    ui.label(
                        f'{invoice_types.get(invoice.get("type"), invoice.get("type", ""))} · '
                        f'{invoice.get("status", "")}'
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
                    if role == "MANAGER" and invoice.get("status") == "PAID" and any(
                        item.get("source_invoice_id") == invoice.get("id")
                        and item.get("status") == "ACTIVE"
                        for item in restrictions_now
                    ):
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
            student_choices = {
                item["id"]: f'{item.get("student_code", "")} – {item.get("full_name", "")}'
                for item in students
            }
            contract_choices = {
                item["id"]: f'{item.get("status", "")} · {item.get("student_id", "")}'
                for item in contracts
            }
            room_choices = {
                item["id"]: f'{item.get("code", "")} · {item.get("availability_status", "")}'
                for item in rooms
            }
            period_choices = {item["id"]: item.get("name", "") for item in periods}
            ui.label("Tạo hóa đơn").classes("nice-title text-xl q-mt-md")

            def create_invoice() -> None:
                def submit(values: dict) -> None:
                    values["contract_id"] = values["contract_id"] or None
                    values["student_id"] = values["student_id"] or None
                    values["room_id"] = values["room_id"] or None
                    values["amount"] = str(values["amount"])
                    values["due_at"] = datetime_to_utc(values["due_at"])
                    get_api().request("/invoices", "POST", values)
                    ui.notify("Đã tạo hóa đơn.", type="positive")
                    ui.navigate.reload()

                open_form_dialog(
                    "Tạo hóa đơn thủ công",
                    [
                        {"name": "type", "label": "Loại hóa đơn", "kind": "select", "options": {"ROOM_RENT": "Tiền phòng", "WATER": "Nước", "FEE": "Phí"}},
                        {"name": "student_id", "label": "Sinh viên", "kind": "select", "options": {"": "Chọn sinh viên", **student_choices}},
                        {"name": "contract_id", "label": "Hợp đồng", "kind": "select", "options": {"": "Không gắn hợp đồng", **contract_choices}, "required": False},
                        {"name": "period_start", "label": "Từ ngày", "input_type": "date"},
                        {"name": "period_end", "label": "Đến ngày", "input_type": "date"},
                        {"name": "amount", "label": "Số tiền", "input_type": "number"},
                        {"name": "due_at", "label": "Hạn thanh toán", "input_type": "datetime-local"},
                        {"name": "reason", "label": "Lý do", "kind": "textarea"},
                    ],
                    submit,
                    submit_label="Tạo hóa đơn",
                )

            ui.button("Tạo hóa đơn", icon="add", on_click=create_invoice).props("outline no-caps")
            ui.label("Ghi chỉ số điện").classes("nice-title text-xl q-mt-lg")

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
                        {"name": "room_id", "label": "Phòng", "kind": "select", "options": room_choices},
                        {"name": "stay_period_id", "label": "Kỳ nội trú", "kind": "select", "options": period_choices},
                        {"name": "billing_month", "label": "Tháng tính phí (ngày đầu tháng)", "input_type": "date"},
                        {"name": "start_kwh", "label": "Chỉ số đầu", "input_type": "number"},
                        {"name": "end_kwh", "label": "Chỉ số cuối", "input_type": "number"},
                        {"name": "due_at", "label": "Hạn thanh toán", "input_type": "datetime-local"},
                    ],
                    submit,
                    submit_label="Ghi chỉ số",
                )

            ui.button("Ghi chỉ số điện", icon="electric_meter", on_click=record_meter).props("outline no-caps")
            ui.label("Điều chỉnh tài chính hợp đồng").classes("nice-title text-xl q-mt-lg")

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
                        {"name": "contract_id", "label": "Hợp đồng", "kind": "select", "options": contract_choices},
                        {"name": "kind", "label": "Loại", "kind": "select", "options": {"CHARGE": "Thu thêm", "REFUND": "Hoàn tiền"}},
                        {"name": "amount", "label": "Số tiền", "input_type": "number"},
                        {"name": "reason", "label": "Lý do", "kind": "textarea"},
                    ],
                    submit,
                    submit_label="Ghi nhận",
                )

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
            selected_room = ui.select(room_choices, label="Phòng", value=next(iter(room_choices), None)).props(
                "outlined"
            ).classes("w-full")
            meter_area = ui.column().classes("w-full")

            def load_meter_history() -> None:
                meter_area.clear()
                if not selected_room.value:
                    with meter_area:
                        ui.label("Chưa có phòng để tra cứu.").classes("nice-muted")
                    return
                try:
                    readings = get_api().request(
                        f"/rooms/{selected_room.value}/meter-readings"
                    ).get("items", [])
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

            ui.button("Xem lịch sử công tơ", icon="history", on_click=load_meter_history).props("outline no-caps")

        ui.label("Danh sách hóa đơn").classes("nice-title text-xl q-mt-lg")
        with ui.row().classes("items-center"):
            ui.button("Lọc", icon="filter_alt", on_click=reload_billing).props("outline no-caps")
            ui.button("Làm mới", icon="refresh", on_click=reload_billing).props("flat no-caps")
        reload_billing()


@ui.page("/invoices", title="Hóa đơn - Ký túc xá")
def invoices_page() -> None:
    if not protect_page():
        return
    shell("Hóa đơn")
    with ui.element("div").classes("nice-page"):
        try:
            invoices = load_list(get_api(), "/invoices")
            restrictions = get_api().request("/restrictions").get("items", [])
            if not invoices:
                ui.label("Chưa có hóa đơn.").classes("nice-muted")
            for invoice in invoices:
                with ui.card().classes("nice-card w-full q-mb-sm"):
                    ui.label(f'{invoice.get("type", "")} · {invoice.get("status", "")}').classes("nice-title")
                    ui.label(f'Số tiền: {invoice.get("amount", "")} · Hạn thanh toán: {invoice.get("due_at", "—")}')
                    ui.label(
                        f'Kỳ: {invoice.get("period_start", "")} – {invoice.get("period_end", "")}'
                    ).classes("nice-muted")
                    ui.label(
                        f'Ngày thanh toán: {invoice.get("paid_at") or "Chưa ghi nhận"}'
                    ).classes("nice-muted")
            ui.label("Hạn chế đăng ký").classes("nice-title text-xl q-mt-lg")
            if not restrictions:
                ui.label("Không có hạn chế đăng ký.").classes("nice-muted")
            for restriction in restrictions:
                ui.label(
                    f'{restriction.get("status", "")} · Hóa đơn: {restriction.get("source_invoice_id", "")}'
                )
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
        try:
            api = get_api()
            zones = load_list(api, "/zones")
            floors = load_list(api, "/floors")
            rooms = load_list(api, "/rooms")
        except RuntimeError as error:
            ui.label(f"Không thể tải cơ sở vật chất: {error}").classes("text-red-7")
            return

        zone_names = {zone["id"]: f'{zone["code"]} – {zone["name"]}' for zone in zones}
        floor_options = {
            floor["id"]: f'{zone_names.get(floor["zone_id"], "Khu")} / {floor["code"]}'
            for floor in floors
        }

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
                    "kind": "select",
                    "options": zone_names,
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
                    "kind": "select",
                    "options": floor_options,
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
            if not zones:
                ui.notify("Cần tạo khu trước khi thêm tầng.", type="warning")
                return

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
            if not floors:
                ui.notify("Cần tạo tầng trước khi thêm phòng.", type="warning")
                return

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

        ui.label("Khu").classes("nice-title text-xl q-mt-md")
        ui.button("Thêm khu", icon="add", on_click=create_zone).props("unelevated no-caps").classes("q-mb-sm")
        crud_table(
            zones,
            [
                {"name": "code", "label": "Mã khu", "field": "code", "sortable": True},
                {"name": "name", "label": "Tên khu", "field": "name", "sortable": True},
                {"name": "gender_designation", "label": "Phân khu", "field": "gender_designation"},
                {"name": "status", "label": "Trạng thái", "field": "status"},
            ],
            edit_zone,
            delete_zone,
        )

        floor_rows = [
            {**floor, "zone_name": zone_names.get(floor.get("zone_id"), "")}
            for floor in floors
        ]
        ui.label("Tầng").classes("nice-title text-xl q-mt-lg")
        ui.button("Thêm tầng", icon="add", on_click=create_floor).props("unelevated no-caps").classes("q-mb-sm")
        crud_table(
            floor_rows,
            [
                {"name": "code", "label": "Mã tầng", "field": "code", "sortable": True},
                {"name": "name", "label": "Tên tầng", "field": "name"},
                {"name": "zone_name", "label": "Khu", "field": "zone_name"},
                {"name": "gender_designation", "label": "Phân khu", "field": "gender_designation"},
                {"name": "status", "label": "Trạng thái", "field": "status"},
            ],
            edit_floor,
            delete_floor,
        )

        room_rows = [
            {**room, "floor_name": floor_options.get(room.get("floor_id"), "")}
            for room in rooms
        ]
        ui.label("Phòng").classes("nice-title text-xl q-mt-lg")
        ui.button("Thêm phòng", icon="add", on_click=create_room).props("unelevated no-caps").classes("q-mb-sm")
        crud_table(
            room_rows,
            [
                {"name": "code", "label": "Mã phòng", "field": "code", "sortable": True},
                {"name": "floor_name", "label": "Tầng", "field": "floor_name"},
                {"name": "occupancy", "label": "Đang ở", "field": "occupancy"},
                {"name": "capacity", "label": "Sức chứa", "field": "capacity"},
                {"name": "availability_status", "label": "Trạng thái", "field": "availability_status"},
            ],
            edit_room,
            delete_room,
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

        def load_periods() -> None:
            periods_area.clear()
            query = {}
            if (search.value or "").strip():
                query["search"] = search.value.strip()
            if status_filter.value:
                query["status"] = status_filter.value
            path = f"/periods?{urlencode(query)}" if query else "/periods"
            try:
                periods = load_list(get_api(), path)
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
                    with ui.expansion("Lịch sử đơn giá điện"):
                        try:
                            tariffs = get_api().request(
                                f'/periods/{period["id"]}/tariffs'
                            ).get("items", [])
                            if not tariffs:
                                ui.label("Chưa có đơn giá điện.").classes("nice-muted")
                            for tariff in tariffs:
                                ui.label(
                                    f'{tariff.get("effective_month", "")} · {tariff.get("unit_price", "")}/kWh'
                                )
                        except RuntimeError as error:
                            ui.label(f"Không thể tải đơn giá: {error}").classes("text-red-7")
                        ui.button("Thêm đơn giá", icon="add", on_click=add_tariff).props("outline no-caps")

        def create_period() -> None:
            def submit(values: dict) -> None:
                get_api().request("/periods", "POST", values)
                ui.notify("Đã tạo kỳ nội trú.", type="positive")
                ui.navigate.reload()

            open_form_dialog("Tạo kỳ nội trú", period_fields(), submit, submit_label="Tạo kỳ")

        with ui.row().classes("w-full items-center"):
            ui.button("Tìm kiếm", icon="search", on_click=load_periods).props("outline no-caps")
            ui.button("Thêm kỳ", icon="add", on_click=create_period).props("unelevated no-caps")
        load_periods()


register_admin_pages(
    protect_page=protect_page,
    shell=shell,
    get_api=get_api,
    current_user=current_user,
    load_list=load_list,
    reason_dialog=reason_dialog,
)

if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host="127.0.0.1",
        port=int(os.getenv("NICEGUI_PORT", "8080")),
        title="Ký túc xá",
        storage_secret=os.getenv("NICEGUI_STORAGE_SECRET", "local-dormitory-development-secret"),
        reload=False,
        show=False,
    )
