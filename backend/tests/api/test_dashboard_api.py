"""API tests for GET /api/v1/dashboard/summary."""

import uuid

from app.extensions import db
from app.models.account import UserAccount
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT
from app.security.sessions import CSRF_TOKEN_KEY, SESSION_ROLE_KEY, SESSION_USER_ID_KEY
from tests.services.test_dashboard import _seed_hand_calculated_fixture


def _login_as(client, user_id, role):
    with client.session_transaction() as sess:
        sess[SESSION_USER_ID_KEY] = str(user_id)
        sess[SESSION_ROLE_KEY] = role
        sess[CSRF_TOKEN_KEY] = "test-csrf"


def _make_account(role: str) -> UserAccount:
    acc = UserAccount(
        id=uuid.uuid4(),
        email_normalized=f"{role.lower()}-{uuid.uuid4().hex[:8]}@example.test",
        password_hash="hashed",
        role=role,
        status="ACTIVE",
    )
    db.session.add(acc)
    db.session.commit()
    return acc


def test_dashboard_api_requires_authentication(db_client):
    resp = db_client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 401
    assert resp.get_json()["error"]["code"] == "unauthorized"


def test_dashboard_api_denies_student_even_with_spoofed_role(db_app, db_client):
    with db_app.app_context():
        student_id = str(_make_account(ROLE_STUDENT).id)
    _login_as(db_client, student_id, ROLE_STUDENT)

    resp = db_client.get("/api/v1/dashboard/summary?role=ADMIN")
    assert resp.status_code == 403
    assert resp.get_json()["error"]["code"] == "forbidden"


def test_dashboard_api_returns_expected_summary_for_manager_and_admin(db_app, db_client):
    with db_app.app_context():
        manager, _as_of = _seed_hand_calculated_fixture()
        manager_id = str(manager.id)
        admin_id = str(_make_account(ROLE_ADMIN).id)

    _login_as(db_client, manager_id, ROLE_MANAGER)
    resp = db_client.get("/api/v1/dashboard/summary?from=2026-10-01&to=2026-10-31")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["student_count"] == 6
    assert body["occupied_beds"] == 6
    assert body["total_capacity"] == 14
    assert body["available_rooms"] == 2
    assert body["maintenance_rooms"] == 1
    assert body["total_collected"] == "1250000.50"
    assert body["payment_status"]["PAID"] == {"count": 3, "amount": "1750000.50"}
    assert body["period"] == {"from": "2026-10-01", "to": "2026-10-31"}

    _login_as(db_client, admin_id, ROLE_ADMIN)
    resp_admin = db_client.get("/api/v1/dashboard/summary")
    assert resp_admin.status_code == 200
    assert resp_admin.get_json()["total_collected"] == "1750000.50"


def test_dashboard_api_rejects_invalid_date_parameters(db_app, db_client):
    with db_app.app_context():
        manager_id = str(_make_account(ROLE_MANAGER).id)
    _login_as(db_client, manager_id, ROLE_MANAGER)

    resp_bad = db_client.get("/api/v1/dashboard/summary?from=not-a-date")
    assert resp_bad.status_code == 400
    assert resp_bad.get_json()["error"]["code"] == "validation_error"

    resp_order = db_client.get("/api/v1/dashboard/summary?from=2026-11-01&to=2026-10-01")
    assert resp_order.status_code == 400
    assert resp_order.get_json()["error"]["code"] == "validation_error"
