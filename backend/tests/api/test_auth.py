"""Tests for Auth API endpoints, real database-backed authentication, CSRF, CORS, and error handling."""

from datetime import datetime, timezone
import uuid

import pytest

from app.extensions import db
from app.models.account import UserAccount
from app.models.history import AuditEvent
from app.modules.auth.schemas import serialize_user
from app.modules.auth.service import AuthService, ConflictError
from app.modules.auth.repository import AuthRepository
from app.services.unit_of_work import UnitOfWork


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


def test_signup_defaults_to_student_and_persists_duplicate_conflict(db_app):
    with db_app.app_context():
        service = AuthService()
        with UnitOfWork():
            user = service.signup(email="  Student@Example.COM ", password="Password123!")
            assert user.id is not None

        assert user.email_normalized == "student@example.com"
        assert user.role == "STUDENT"
        assert user.status == "ACTIVE"

        persisted = AuthRepository().get_by_email("student@example.com")
        assert persisted is not None
        assert persisted.id == user.id
        audit = db.session.query(AuditEvent).filter_by(record_id=user.id, action="REGISTER").one()
        assert audit.actor_id == user.id

        with pytest.raises(ConflictError):
            service.signup(email="student@example.com", password="Password123!")


def test_login_blocks_inactive_locked_and_deleted_accounts(db_app):
    with db_app.app_context():
        service = AuthService()
        with UnitOfWork():
            user = service.signup(email="user@example.com", password="Password123!")

        assert service.login(email="USER@example.com", password="Password123!").id == user.id

        user.status = "LOCKED"
        db.session.commit()
        with pytest.raises(PermissionError):
            service.login(email="user@example.com", password="Password123!")

        user.status = "INACTIVE"
        db.session.commit()
        with pytest.raises(PermissionError):
            service.login(email="user@example.com", password="Password123!")

        user.status = "ACTIVE"
        user.is_deleted = True
        user.deleted_at = datetime.now(timezone.utc)
        user.deleted_by = user.id
        db.session.commit()
        with pytest.raises(PermissionError):
            service.login(email="user@example.com", password="Password123!")


def test_promote_role_rules_and_persists_role_change(db_app):
    with db_app.app_context():
        service = AuthService()
        with UnitOfWork():
            student = service.signup(email="s1@example.com", password="Password123!")
            manager = UserAccount(
                id=uuid.uuid4(),
                email_normalized="manager@example.com",
                password_hash="hashed",
                role="MANAGER",
                status="ACTIVE",
                is_deleted=False,
            )
            admin = UserAccount(
                id=uuid.uuid4(),
                email_normalized="admin@example.com",
                password_hash="hashed",
                role="ADMIN",
                status="ACTIVE",
                is_deleted=False,
            )
            db.session.add_all([manager, admin])

        with pytest.raises(PermissionError):
            service.promote_role(
                actor={"id": str(manager.id), "role": "MANAGER"},
                target_user_id=student.id,
                new_role="MANAGER",
            )

        with pytest.raises(PermissionError):
            service.promote_role(
                actor={"id": str(student.id), "role": "ADMIN"},
                target_user_id=student.id,
                new_role="STUDENT",
            )

        with UnitOfWork():
            promoted = service.promote_role(
                actor={"id": str(admin.id), "role": "ADMIN"},
                target_user_id=student.id,
                new_role="MANAGER",
                reason="Appointed dorm manager",
            )

        assert promoted.role == "MANAGER"
        assert AuthRepository().get_by_id(student.id).role == "MANAGER"
        audit = db.session.query(AuditEvent).filter_by(record_id=student.id, action="ROLE_CHANGE").one()
        assert audit.actor_id == admin.id
        assert audit.reason == "Appointed dorm manager"


def test_auth_http_endpoints_and_error_handling(db_client):
    client = db_client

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


def test_auth_register_login_me_logout_persist_real_account(db_app, db_client):
    db_app.config["CSRF_ENABLED"] = False
    register = db_client.post(
        "/api/v1/auth/register",
        json={"email": "api-user@example.com", "password": "Password123!"},
    )
    assert register.status_code == 201
    user_id = register.get_json()["user"]["id"]

    login = db_client.post(
        "/api/v1/auth/login",
        json={"email": "API-USER@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200

    me = db_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["id"] == user_id

    logout = db_client.post("/api/v1/auth/logout")
    assert logout.status_code == 200

    with db_app.app_context():
        persisted = AuthRepository().get_by_email("api-user@example.com")
        assert persisted is not None
        assert str(persisted.id) == user_id


def test_csrf_blocks_mutating_cookie_request_without_token(db_app, db_client):
    db_app.config["CSRF_ENABLED"] = True
    client = db_client

    with db_app.app_context():
        with UnitOfWork():
            user = AuthService().signup(email="csrf@example.com", password="Password123!")
        user_id = str(user.id)

    with client.session_transaction() as sess:
        sess["actor_id"] = user_id
        sess["actor_role"] = "STUDENT"
        sess["csrf_token"] = "valid-csrf-token"

    # Missing X-CSRF-Token -> 403
    resp = client.post("/api/v1/auth/logout")
    assert resp.status_code == 403

    # Valid X-CSRF-Token -> 200
    resp_ok = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "valid-csrf-token"})
    assert resp_ok.status_code == 200


def test_me_returns_csrf_token_for_existing_session(db_app, db_client):
    db_app.config["CSRF_ENABLED"] = True
    with db_app.app_context():
        with UnitOfWork():
            user = AuthService().signup(email="resume@example.com", password="Password123!")
        user_id = str(user.id)
    with db_client.session_transaction() as sess:
        sess["actor_id"] = user_id
        sess["actor_role"] = "STUDENT"
        sess["csrf_token"] = "existing-csrf-token"

    response = db_client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.get_json()["csrf_token"] == "existing-csrf-token"
    assert response.headers["Cache-Control"] == "no-store"
    assert db_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": response.get_json()["csrf_token"]},
    ).status_code == 200


def test_registration_creates_profile_atomically_and_rejects_duplicate(db_app, db_client):
    profile = {
        "student_code": "SV-001", "full_name": "Synthetic Student",
        "cccd": "000000000001", "date_of_birth": "2004-01-02",
        "gender": "FEMALE", "phone_number": "0000000000",
        "address": "Synthetic address", "faculty": "Computing",
        "class_name": "A1", "academic_year": "2023",
    }
    response = db_client.post("/api/v1/auth/register", json={
        "email": "one@example.com", "password": "Password123!", "profile": profile,
    })
    assert response.status_code == 201
    assert response.get_json()["user"]["role"] == "STUDENT"
    assert db_client.post("/api/v1/auth/logout").status_code == 200
    duplicate = db_client.post("/api/v1/auth/register", json={
        "email": "two@example.com", "password": "Password123!", "profile": profile,
    })
    assert duplicate.status_code in (400, 409)
    duplicate_cccd = db_client.post("/api/v1/auth/register", json={
        "email": "three@example.com", "password": "Password123!",
        "profile": {**profile, "student_code": "SV-003"},
    })
    assert duplicate_cccd.status_code in (400, 409)
    with db_app.app_context():
        assert AuthRepository().get_by_email("two@example.com") is None
        assert AuthRepository().get_by_email("three@example.com") is None


def test_registration_rejects_invalid_profile_without_creating_account(db_app, db_client):
    response = db_client.post("/api/v1/auth/register", json={
        "email": "invalid-profile@example.com", "password": "Password123!", "profile": {},
    })
    assert response.status_code == 400
    with db_app.app_context():
        assert AuthRepository().get_by_email("invalid-profile@example.com") is None


def test_cors_allowlist_headers(db_app, db_client):
    db_app.config["CORS_ALLOWED_ORIGINS"] = ["http://localhost:5500"]
    client = db_client

    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5500"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://localhost:5500"
    assert allowed.headers.get("Access-Control-Allow-Credentials") == "true"

    disallowed = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert "Access-Control-Allow-Origin" not in disallowed.headers
