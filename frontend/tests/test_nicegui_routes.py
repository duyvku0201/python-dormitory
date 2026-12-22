from io import BytesIO
from urllib.error import HTTPError

import pytest

from frontend import nicegui_app


def test_nicegui_registers_all_mvp_pages():
    paths = {route.path for route in nicegui_app.app.routes}
    assert {
        "/",
        "/register",
        "/dashboard",
        "/profile",
        "/applications",
        "/contracts",
        "/invoices",
        "/students",
        "/facilities",
        "/periods",
        "/billing",
        "/incidents",
        "/announcements",
        "/trash",
        "/history",
        "/audit",
    }.issubset(paths)


def test_api_client_preserves_conflict_status():
    class ConflictOpener:
        def open(self, request, timeout):
            raise HTTPError(
                request.full_url,
                409,
                "Conflict",
                {},
                BytesIO(b'{"error":{"code":"conflict","message":"Stale version"}}'),
            )

    api = nicegui_app.ApiClient("http://example.test/api/v1")
    api.opener = ConflictOpener()
    with pytest.raises(RuntimeError) as caught:
        api.request("/rooms/example", "PATCH", {"expected_version": 1})
    assert caught.value.status_code == 409
