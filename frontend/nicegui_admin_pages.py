from __future__ import annotations

import json
from typing import Callable
from urllib.parse import urlencode

from nicegui import ui


def _safe_json(value: object) -> str:
    def redact(key: str, item: object) -> object:
        if key.lower() == "cccd" and isinstance(item, str):
            return "*" * max(0, len(item) - 4) + item[-4:]
        if isinstance(item, dict):
            return {name: redact(name, child) for name, child in item.items()}
        if isinstance(item, list):
            return [redact(key, child) for child in item]
        return item

    return json.dumps(redact("", value), ensure_ascii=False, indent=2, default=str)


def register_admin_pages(
    *,
    protect_page: Callable[[], bool],
    shell: Callable[[str], None],
    get_api: Callable[[], object],
    current_user: Callable[[], dict | None],
    load_page: Callable[..., tuple[list[dict], int, int]],
    load_page_data: Callable[..., tuple[dict, int]],
    pagination_controls: Callable[..., Callable[[int, int], None]],
    reason_dialog: Callable[[str, Callable[[str], None]], None],
    display_value: Callable[[object], str],
) -> None:
    @ui.page("/trash", title="Thùng rác - Ký túc xá")
    def trash_page() -> None:
        if not protect_page():
            return
        shell("Thùng rác")
        if current_user().get("role") not in {"ADMIN", "MANAGER"}:
            ui.label("Bạn không có quyền truy cập thùng rác.").classes("text-red-7")
            return
        with ui.element("div").classes("nice-page"):
            entity_type = ui.select(
                {
                    "": "Tất cả",
                    "STUDENT": "Sinh viên",
                    "ZONE": "Khu",
                    "FLOOR": "Tầng",
                    "ROOM": "Phòng",
                },
                label="Loại dữ liệu",
                value="",
            ).props("outlined").classes("w-full")
            actions_area = ui.row().classes("w-full items-center")
            table_area = ui.column().classes("w-full")

            def load_trash(page: int = 1) -> None:
                table_area.clear()
                try:
                    query = f"?{urlencode({'entity_type': entity_type.value})}" if entity_type.value else ""
                    items, page, total = load_page(get_api(), f"/trash{query}", page)
                    update_trash_pagination(page, total)
                except (RuntimeError, AttributeError) as error:
                    with table_area:
                        ui.label(f"Không thể tải thùng rác: {error}").classes("text-red-7")
                    return
                with table_area:
                    if not items:
                        ui.label("Thùng rác trống.").classes("nice-muted")
                    for item in items:
                        with ui.card().classes("nice-card w-full"):
                            ui.label(f'{display_value(item.get("entity_type", ""))}: {item.get("label", item.get("id", ""))}')
                            ui.label(f'Đã xóa: {item.get("deleted_at", "—")}').classes("nice-muted")

                            def restore(record: dict = item) -> None:
                                def submit(reason: str) -> None:
                                    body = {"reason": reason}
                                    if record.get("version_id") is not None:
                                        body["expected_version"] = record["version_id"]
                                    get_api().request(
                                        f'/trash/{record["entity_type"]}/{record["id"]}/restore',
                                        "POST",
                                        body,
                                    )
                                    ui.notify("Đã khôi phục bản ghi.", type="positive")
                                    ui.navigate.reload()

                                reason_dialog("Khôi phục bản ghi", submit)

                            ui.button("Khôi phục", icon="restore", on_click=restore).props("outline no-caps")

            with actions_area:
                ui.button("Lọc", icon="filter_alt", on_click=lambda: load_trash()).props("unelevated no-caps")
                ui.button("Làm mới", icon="refresh", on_click=lambda: load_trash()).props("outline no-caps")
            update_trash_pagination = pagination_controls(load_trash)
            load_trash()

    @ui.page("/history", title="Lịch sử phiên bản - Ký túc xá")
    def history_page() -> None:
        if not protect_page():
            return
        shell("Lịch sử phiên bản")
        if current_user().get("role") not in {"ADMIN", "MANAGER"}:
            ui.label("Bạn không có quyền xem lịch sử phiên bản.").classes("text-red-7")
            return
        with ui.element("div").classes("nice-page"):
            entity_type = ui.select(
                {
                    "STUDENT": "Sinh viên",
                    "ROOM": "Phòng",
                    "APPLICATION": "Đơn đăng ký",
                    "CONTRACT": "Hợp đồng",
                    "INVOICE": "Hóa đơn",
                },
                label="Loại dữ liệu",
                value="STUDENT",
            ).props("outlined").classes("w-full")
            entity_id = ui.input("ID bản ghi").props("outlined").classes("w-full")
            actions_area = ui.row().classes("w-full items-center")
            results = ui.column().classes("w-full")

            def search_versions(page: int = 1) -> None:
                results.clear()
                record_id = (entity_id.value or "").strip()
                if not record_id:
                    ui.notify("Nhập ID bản ghi cần tra cứu.", type="warning")
                    return
                base = f"/history/{entity_type.value}/{record_id}"
                try:
                    data, page = load_page_data(get_api(), f"{base}/versions", page)
                    items = data["items"]
                    update_version_pagination(page, data["total"])
                except (RuntimeError, AttributeError) as error:
                    ui.notify(f"Không thể tải lịch sử: {error}", type="negative")
                    return
                if not items:
                    with results:
                        ui.label("Bản ghi chưa có phiên bản.").classes("nice-muted")
                    return
                current_version = data.get("current_version")
                if not isinstance(current_version, int) or current_version < 1:
                    with results:
                        ui.label("Không thể xác định phiên bản hiện tại để khôi phục.").classes("text-red-7")
                    return
                for item in items:
                    with results, ui.card().classes("nice-card w-full q-mb-sm"):
                        ui.label(f'Phiên bản {item["version_no"]}').classes("nice-title text-lg")
                        ui.label(f'{item.get("created_at", "")} · {item.get("reason") or "Không có lý do"}').classes("nice-muted")
                        snapshot = ui.column().classes("w-full")

                        def show_snapshot(
                            target: dict = item,
                            target_area=snapshot,
                            request_path=base,
                        ) -> None:
                            target_area.clear()
                            try:
                                data = get_api().request(
                                    f'{request_path}/versions/{target["version_no"]}'
                                )
                                version = data.get("version", data)
                                content = version.get(
                                    "snapshot_json",
                                    version.get("snapshot", target.get("snapshot_json", {})),
                                )
                                with target_area:
                                    ui.code(_safe_json(content), language="json").classes("w-full")
                            except (RuntimeError, AttributeError) as error:
                                with target_area:
                                    ui.label(f"Không thể tải phiên bản: {error}").classes("text-red-7")

                        def restore_version(
                            target: dict = item,
                            request_path=base,
                            expected=current_version,
                        ) -> None:
                            def submit(reason: str) -> None:
                                result = get_api().request(
                                    f"{request_path}/restore",
                                    "POST",
                                    {
                                        "version_no": target["version_no"],
                                        "expected_version": expected,
                                        "reason": reason,
                                    },
                                )
                                ui.notify(
                                    f'Đã tạo phiên bản {result.get("version_id", "")} từ dữ liệu đã chọn.',
                                    type="positive",
                                )
                                ui.navigate.reload()

                            reason_dialog(
                                f'Khôi phục phiên bản {target["version_no"]}',
                                submit,
                            )

                        with ui.row().classes("items-center"):
                            ui.button("Xem dữ liệu", icon="visibility", on_click=show_snapshot).props("outline no-caps")
                            ui.button("Khôi phục", icon="restore", on_click=restore_version).props("outline no-caps")

            with actions_area:
                ui.button("Tải lịch sử", icon="search", on_click=lambda: search_versions()).props("unelevated no-caps")
            update_version_pagination = pagination_controls(search_versions)
            results

    @ui.page("/audit", title="Nhật ký kiểm toán - Ký túc xá")
    def audit_page() -> None:
        if not protect_page():
            return
        shell("Nhật ký kiểm toán")
        if current_user().get("role") != "ADMIN":
            ui.label("Chỉ quản trị viên được xem nhật ký kiểm toán.").classes("text-red-7")
            return
        with ui.element("div").classes("nice-page"):
            entity_type = ui.input("Loại dữ liệu").props("outlined").classes("w-full")
            record_id = ui.input("ID bản ghi").props("outlined").classes("w-full")
            actor_id = ui.input("ID người thực hiện").props("outlined").classes("w-full")
            action = ui.input("Hành động").props("outlined").classes("w-full")
            actions_area = ui.row().classes("w-full items-center")
            event_area = ui.column().classes("w-full")

            def load_events(page: int = 1) -> None:
                event_area.clear()
                filters = {
                    "entity_type": entity_type.value,
                    "record_id": record_id.value,
                    "actor_id": actor_id.value,
                    "action": action.value,
                }
                query = urlencode({key: value.strip() for key, value in filters.items() if value and value.strip()})
                try:
                    items, page, total = load_page(get_api(), f"/audit-events?{query}", page)
                    update_audit_pagination(page, total)
                except RuntimeError as error:
                    with event_area:
                        ui.label(f"Không thể tải nhật ký: {error}").classes("text-red-7")
                    return
                with event_area:
                    if not items:
                        ui.label("Không có sự kiện kiểm toán phù hợp.").classes("nice-muted")
                    for event in items:
                        with ui.card().classes("nice-card w-full q-mb-sm"):
                            ui.label(f'{display_value(event.get("action", ""))} · {display_value(event.get("entity_type", ""))}').classes("nice-title")
                            ui.label(
                                f'{event.get("occurred_at", "")} · Bản ghi: {event.get("record_id", "")} · '
                                f'Người thực hiện: {event.get("actor_id") or "Hệ thống"}'
                            )
                            ui.label(
                                f'Phiên bản: {event.get("previous_version") or "—"} → '
                                f'{event.get("new_version") or "—"} · Lý do: {event.get("reason") or "—"}'
                            ).classes("nice-muted")
                            if event.get("change_details"):
                                with ui.expansion("Chi tiết thay đổi"):
                                    ui.code(_safe_json(event["change_details"]), language="json").classes("w-full")

            with actions_area:
                ui.button("Lọc", icon="filter_alt", on_click=lambda: load_events()).props("unelevated no-caps")
                ui.button("Làm mới", icon="refresh", on_click=lambda: load_events()).props("outline no-caps")
            update_audit_pagination = pagination_controls(load_events)
            load_events()
