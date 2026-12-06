"""Tests for Auth API endpoints, real UserAccount alignment, CSRF, CORS, and error handling."""

import uuid
import pytest

from app import create_app
from app.models.account import UserAccount
from app.modules.auth.schemas import serialize_user
from app.modules.auth.service import AuthService, ConflictError


class _InMemoryUserAccountRepo:
    """In-memory repo using real UserAccount model instances."""

    def __init__(self):
        self.users_by_email = {}
        self.users_by_id = {}
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def get_by_email(self, email_normalized: str):
        return self.users_by_email.get(email_normalized)

    def get_by_id(self, user_id):
        return self.users_by_id.get(user_id)

    def create_user(self, *, email_normalized: str, password_hash: str, role: str):
        user = UserAccount(
            id=uuid.uuid4(),
            email_normalized=email_normalized,
            password_hash=password_hash,
            role=role,
            status="ACTIVE",
            is_deleted=False,
        )
        self.users_by_email[email_normalized] = user
        self.users_by_id[user.id] = user
        return user


def test_serialize_user_works_with_real_user_account_model():
    user = UserAccount(
        id=uuid.uuid4(),
        email_normalized="sv@example.com",
        password_hash="hashed",
        role="STUDENT",
        status="LOCKED",
        is_deleted=False,
    )
    data = serialize_user(user)
    assert data["email"] == "sv@example.com"
    assert data["status"] == "LOCKED"
    assert data["is_active"] is False


def test_signup_defaults_to_student_and_duplicate_raises_conflict_409():
    repo = _InMemoryUserAccountRepo()
    service = AuthService(repo=repo, session=repo)

    user = service.signup(email="  Student@Example.COM ", password="Password123!")
    assert user.email_normalized == "student@example.com"
    assert user.role == "STUDENT"
    assert user.status == "ACTIVE"

    with pytest.raises(ConflictError):
        service.signup(email="student@example.com", password="Password123!")


def test_login_blocks_inactive_locked_and_deleted_accounts():
    repo = _InMemoryUserAccountRepo()
    service = AuthService(repo=repo, session=repo)
    user = service.signup(email="user@example.com", password="Password123!")

    # Active works
    assert service.login(email="USER@example.com", password="Password123!").id == user.id

    # LOCKED blocked
    user.status = "LOCKED"
    with pytest.raises(PermissionError):
        service.login(email="user@example.com", password="Password123!")

    # INACTIVE blocked
    user.status = "INACTIVE"
    with pytest.raises(PermissionError):
        service.login(email="user@example.com", password="Password123!")

    # Soft-deleted blocked even if ACTIVE
    user.status = "ACTIVE"
    user.is_deleted = True
    with pytest.raises(PermissionError):
        service.login(email="user@example.com", password="Password123!")


def test_promote_role_rules_and_self_demotion_blocked():
    repo = _InMemoryUserAccountRepo()
    service = AuthService(repo=repo, session=repo)
    student = service.signup(email="s1@example.com", password="Password123!")
    admin_id = uuid.uuid4()

    # Non-admin blocked
    with pytest.raises(PermissionError):
        service.promote_role(
            actor={"id": uuid.uuid4(), "role": "MANAGER"},
            target_user_id=student.id,
            new_role="MANAGER",
        )

    # Self-role change blocked
    with pytest.raises(PermissionError):
        service.promote_role(
            actor={"id": str(student.id), "role": "ADMIN"},
            target_user_id=student.id,
            new_role="STUDENT",
        )

    # Admin can promote STUDENT -> MANAGER
    promoted = service.promote_role(
        actor={"id": admin_id, "role": "ADMIN"},
        target_user_id=student.id,
        new_role="MANAGER",
        reason="Appointed dorm manager",
    )
    assert promoted.role == "MANAGER"


def test_auth_http_endpoints_and_error_handling():
    app = create_app("testing")
    client = app.test_client()

    # /me requires auth
    assert client.get("/api/v1/auth/me").status_code == 401

    # /logout requires auth
    assert client.post("/api/v1/auth/logout").status_code == 401

    # /register exists and validates non-dict JSON safely (400, not 500)
    resp = client.post("/api/v1/auth/register", json=["invalid"])
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "validation_error"

    # Invalid JSON type on /login returns 400, not 500
    resp_login = client.post("/api/v1/auth/login", json=123)
    assert resp_login.status_code == 400


def test_csrf_blocks_mutating_cookie_request_without_token():
    app = create_app("testing")
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()

    with client.session_transaction() as sess:
        sess["actor_id"] = str(uuid.uuid4())
        sess["actor_role"] = "STUDENT"
        sess["csrf_token"] = "valid-csrf-token"

    # Missing X-CSRF-Token -> 403
    resp = client.post("/api/v1/auth/logout")
    assert resp.status_code == 403

    # Valid X-CSRF-Token -> 200
    resp_ok = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "valid-csrf-token"})
    assert resp_ok.status_code == 200


def test_cors_allowlist_headers():
    app = create_app("testing")
    app.config["CORS_ALLOWED_ORIGINS"] = ["http://localhost:5500"]
    client = app.test_client()

    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5500"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://localhost:5500"
    assert allowed.headers.get("Access-Control-Allow-Credentials") == "true"

    disallowed = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert "Access-Control-Allow-Origin" not in disallowed.headers
