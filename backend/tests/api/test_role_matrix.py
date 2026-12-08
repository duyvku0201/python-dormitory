"""Cross-endpoint role authorization matrix tests for /api/v1."""

import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT
from app.security.sessions import CSRF_TOKEN_KEY, SESSION_ROLE_KEY, SESSION_USER_ID_KEY


def _login_as(client, user_id: str, role: str):
    with client.session_transaction() as sess:
        sess[SESSION_USER_ID_KEY] = user_id
        sess[SESSION_ROLE_KEY] = role
        sess[CSRF_TOKEN_KEY] = "test-csrf"


def _seed_role_accounts():
    accounts = {}
    for role in (ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT):
        acc = UserAccount(
            id=uuid.uuid4(),
            email_normalized=f"{role.lower()}-{uuid.uuid4().hex[:8]}@example.test",
            password_hash="hashed",
            role=role,
            status="ACTIVE",
        )
        db.session.add(acc)
        db.session.flush()
        accounts[role] = str(acc.id)
    db.session.commit()
    return accounts


@pytest.mark.parametrize(
    "method,path,expected_unauth,expected_student,expected_manager,expected_admin",
    [
        ("GET", "/api/v1/dashboard/summary", 401, 403, 200, 200),
        ("GET", "/api/v1/audit-events", 401, 403, 403, 200),
        ("GET", "/api/v1/trash", 401, 403, 200, 200),
        ("GET", "/api/v1/students", 401, 403, 200, 200),
        ("GET", "/api/v1/zones", 401, 403, 200, 200),
        ("GET", "/api/v1/periods", 401, 403, 200, 200),
        ("GET", "/api/v1/announcements", 401, 200, 200, 200),
    ],
)
def test_api_role_matrix(
    db_app,
    db_client,
    method,
    path,
    expected_unauth,
    expected_student,
    expected_manager,
    expected_admin,
):
    with db_app.app_context():
        accounts = _seed_role_accounts()

    # Unauthenticated
    resp_unauth = db_client.open(path, method=method)
    assert resp_unauth.status_code == expected_unauth
    assert resp_unauth.headers.get("X-Request-ID")

    # Student (also attempts spoofed query params)
    _login_as(db_client, accounts[ROLE_STUDENT], ROLE_STUDENT)
    resp_student = db_client.open(f"{path}?role=ADMIN&actor_id={accounts[ROLE_ADMIN]}", method=method)
    assert resp_student.status_code == expected_student
    if expected_student == 403:
        assert resp_student.get_json()["error"]["code"] == "forbidden"

    # Manager
    _login_as(db_client, accounts[ROLE_MANAGER], ROLE_MANAGER)
    resp_manager = db_client.open(path, method=method)
    assert resp_manager.status_code == expected_manager

    # Admin
    _login_as(db_client, accounts[ROLE_ADMIN], ROLE_ADMIN)
    resp_admin = db_client.open(path, method=method)
    assert resp_admin.status_code == expected_admin
