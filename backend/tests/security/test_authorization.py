"""Tests for password hashing, session actor extraction, and RBAC/ownership policies."""

import uuid
import pytest

from app.security.passwords import hash_password, verify_password
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    ForbiddenError,
    UnauthorizedError,
    require_owner_or_roles,
    require_roles,
)


def test_password_hashing_and_verification():
    hashed = hash_password("StrongPass123!")
    assert hashed != "StrongPass123!"
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_require_roles_rejects_unauthenticated_and_unauthorized():
    with pytest.raises(UnauthorizedError):
        require_roles(None, {ROLE_ADMIN})

    student_actor = {"id": uuid.uuid4(), "role": ROLE_STUDENT}
    with pytest.raises(ForbiddenError):
        require_roles(student_actor, {ROLE_ADMIN, ROLE_MANAGER})

    admin_actor = {"id": uuid.uuid4(), "role": ROLE_ADMIN}
    require_roles(admin_actor, {ROLE_ADMIN})


def test_require_owner_or_roles_enforces_student_ownership():
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    student_actor = {"id": owner_id, "role": ROLE_STUDENT}
    manager_actor = {"id": uuid.uuid4(), "role": ROLE_MANAGER}

    # Owner allowed
    require_owner_or_roles(student_actor, owner_id, {ROLE_ADMIN, ROLE_MANAGER})

    # Other student forbidden
    with pytest.raises(ForbiddenError):
        require_owner_or_roles(student_actor, other_id, {ROLE_ADMIN, ROLE_MANAGER})

    # Manager allowed
    require_owner_or_roles(manager_actor, other_id, {ROLE_ADMIN, ROLE_MANAGER})

    # None owner_id rejected
    with pytest.raises(ForbiddenError):
        require_owner_or_roles(student_actor, None, {ROLE_ADMIN, ROLE_MANAGER})

    # Invalid role in actor rejected
    with pytest.raises(UnauthorizedError):
        require_roles({"id": owner_id, "role": "INVALID_ROLE"}, {ROLE_STUDENT})


def test_conflict_and_soft_delete_errors_return_409():
    from app import create_app
    from app.services.soft_delete import SoftDeleteError

    app = create_app("testing")

    @app.get("/_test/soft-delete-conflict")
    def _raise_soft_delete():
        raise SoftDeleteError("Cannot delete occupied room")

    client = app.test_client()
    resp = client.get("/_test/soft-delete-conflict")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict"
