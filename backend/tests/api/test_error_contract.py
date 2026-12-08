"""Contract tests for REST error envelopes, request IDs, validation, and pagination."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import UnprocessableEntity

from app import create_app
from app.api.pagination import MAX_PAGE_SIZE, parse_pagination_params
from app.api.response import paginated_response
from app.api.validation import (
    parse_expected_version,
    parse_iso_date,
    parse_positive_int,
    parse_uuid,
    require_no_unknown_fields,
    require_reason,
)
from app.security.permissions import ForbiddenError, UnauthorizedError
from app.services.unit_of_work import OptimisticLockError


def _make_contract_app():
    app = create_app("testing")

    @app.get("/_test/400")
    def _bad():
        raise ValueError("Invalid parameter")

    @app.get("/_test/401")
    def _unauth():
        raise UnauthorizedError("Login required")

    @app.get("/_test/403")
    def _forbid():
        raise ForbiddenError("Denied")

    @app.get("/_test/404")
    def _missing():
        raise LookupError("Missing item")

    @app.get("/_test/409")
    def _conflict():
        raise OptimisticLockError("Stale version")

    @app.get("/_test/409-sql")
    def _sql_conflict():
        raise IntegrityError("SELECT secret FROM users", {"password": "pw"}, Exception("dup"))

    @app.get("/_test/422")
    def _unprocessable():
        raise UnprocessableEntity("Invalid state transition")

    @app.get("/_test/500")
    def _boom():
        raise RuntimeError("SECRET_DB_PASSWORD=supersecret SELECT * FROM students")

    return app


def _assert_error_envelope(response, expected_status: int, expected_code: str):
    assert response.status_code == expected_status
    body = response.get_json()
    assert isinstance(body, dict)
    assert "error" in body
    err = body["error"]
    assert err["code"] == expected_code
    assert isinstance(err["message"], str) and err["message"]
    assert isinstance(err["details"], dict)
    assert response.headers.get("X-Request-ID")
    return body


def test_error_envelope_covers_standard_http_statuses():
    app = _make_contract_app()
    client = app.test_client()

    _assert_error_envelope(client.get("/_test/400"), 400, "validation_error")
    _assert_error_envelope(client.get("/_test/401"), 401, "unauthorized")
    _assert_error_envelope(client.get("/_test/403"), 403, "forbidden")
    _assert_error_envelope(client.get("/_test/404"), 404, "not_found")
    _assert_error_envelope(client.get("/_test/409"), 409, "conflict")
    _assert_error_envelope(client.get("/_test/422"), 422, "unprocessable_entity")


def test_sql_and_unexpected_errors_do_not_leak_secrets_or_sql():
    app = _make_contract_app()
    client = app.test_client()

    sql_body = _assert_error_envelope(client.get("/_test/409-sql"), 409, "conflict")
    assert "SELECT" not in str(sql_body)
    assert "password" not in str(sql_body).lower()

    boom_resp = client.get("/_test/500")
    boom_body = _assert_error_envelope(boom_resp, 500, "internal_error")
    assert "supersecret" not in str(boom_body)
    assert "SELECT" not in str(boom_body)
    assert boom_body["error"]["details"]["request_id"] == boom_resp.headers["X-Request-ID"]


def test_request_id_propagates_valid_value_and_replaces_malformed_value():
    app = create_app("testing")
    client = app.test_client()

    valid_id = "req-abc_123"
    resp_ok = client.get("/api/v1/health", headers={"X-Request-ID": valid_id})
    assert resp_ok.status_code == 200
    assert resp_ok.headers["X-Request-ID"] == valid_id

    bad_id = "bad id with spaces!" + ("x" * 100)
    resp_bad = client.get("/api/v1/health", headers={"X-Request-ID": bad_id})
    assert resp_bad.status_code == 200
    returned = resp_bad.headers["X-Request-ID"]
    assert returned != bad_id
    uuid.UUID(returned)


def test_validation_helpers():
    assert parse_positive_int("5", "page") == 5
    assert parse_positive_int(None, "page", default=1) == 1
    with pytest.raises(ValueError, match="page"):
        parse_positive_int("0", "page")
    with pytest.raises(ValueError, match="page_size"):
        parse_positive_int(str(MAX_PAGE_SIZE + 1), "page_size", maximum=MAX_PAGE_SIZE)

    valid_uuid = str(uuid.uuid4())
    assert parse_uuid(valid_uuid, "id") == valid_uuid
    with pytest.raises(ValueError, match="id"):
        parse_uuid("not-a-uuid", "id")

    assert str(parse_iso_date("2026-10-15", "from")) == "2026-10-15"
    assert parse_iso_date("", "from") is None
    with pytest.raises(ValueError, match="from"):
        parse_iso_date("15-10-2026", "from")

    payload = {"expected_version": 3, "reason": "  Approved correction  "}
    assert parse_expected_version(payload) == 3
    assert require_reason(payload) == "Approved correction"
    require_no_unknown_fields(payload)

    with pytest.raises(ValueError, match="Unknown"):
        require_no_unknown_fields({"extra": 1})


def test_pagination_helper_and_response_envelope():
    params = parse_pagination_params(
        {"page": "2", "page_size": "15", "sort_by": "created_at", "sort_order": "asc"},
        allowed_sort_fields={"created_at", "name"},
        default_sort="created_at",
    )
    assert params.page == 2
    assert params.page_size == 15
    assert params.offset == 15
    assert params.sort_by == "created_at"
    assert params.sort_order == "asc"

    with pytest.raises(ValueError, match="sort_by"):
        parse_pagination_params({"sort_by": "password_hash"}, allowed_sort_fields={"created_at"})

    with pytest.raises(ValueError, match="sort_order"):
        parse_pagination_params({"sort_order": "sideways"})

    app = create_app("testing")
    with app.app_context():
        resp, status = paginated_response([{"id": "1"}], total=31, page=2, page_size=15)
        assert status == 200
        assert resp.get_json() == {
            "items": [{"id": "1"}],
            "total": 31,
            "page": 2,
            "page_size": 15,
            "total_pages": 3,
        }
