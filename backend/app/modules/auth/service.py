"""Authentication and role-management service."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import validate_email
from app.security.passwords import (
    dummy_verify_password,
    hash_password,
    verify_password,
)
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    ForbiddenError,
    UnauthorizedError,
    require_roles,
)
from app.services.audit import record_audit_event

ASSIGNABLE_ROLES = frozenset({ROLE_STUDENT, ROLE_MANAGER})


class ConflictError(ValueError):
    """Raised when a resource conflicts with existing state (HTTP 409)."""

    status_code = 409
    code = "conflict"


class AuthService:
    """Business logic for signup/register, login, and role promotion."""

    def __init__(self, repo: AuthRepository | None = None, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else AuthRepository(session=self.session)

    def signup(self, *, email: str, password: str) -> Any:
        normalized = validate_email(email)
        if self.repo.get_by_email(normalized) is not None:
            raise ConflictError("An account with this email already exists")
        pw_hash = hash_password(password)
        user = self.repo.create_user(
            email_normalized=normalized,
            password_hash=pw_hash,
            role=ROLE_STUDENT,
        )
        record_audit_event(
            session=self.session,
            actor_id=user.id,
            action="REGISTER",
            entity_type="USER_ACCOUNT",
            record_id=user.id,
        )
        return user

    def login(self, *, email: str, password: str) -> Any:
        normalized = validate_email(email)
        if not isinstance(password, str) or not password:
            raise UnauthorizedError("Invalid email or password")

        user = self.repo.get_by_email(normalized)
        if user is None:
            dummy_verify_password(password)
            raise UnauthorizedError("Invalid email or password")

        if not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")

        if getattr(user, "is_deleted", False) or getattr(user, "status", None) != "ACTIVE":
            raise UnauthorizedError("Account is inactive or locked")

        return user

    def promote_role(
        self,
        *,
        actor: dict[str, Any] | None,
        target_user_id: Any,
        new_role: str,
        reason: str | None = None,
    ) -> Any:
        verified = require_roles(actor, {ROLE_ADMIN})
        if str(verified["id"]) == str(target_user_id):
            raise ForbiddenError("Administrator cannot change their own role")

        if not isinstance(new_role, str):
            raise ValueError("Role must be a string")
        normalized_role = new_role.strip().upper()
        if normalized_role not in ASSIGNABLE_ROLES:
            raise ValueError(f"Unsupported assignable role: {new_role}")

        user = self.repo.get_by_id(target_user_id)
        if user is None:
            raise LookupError("User not found")

        prev_role = user.role
        user.role = normalized_role
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="ROLE_CHANGE",
            entity_type="USER_ACCOUNT",
            record_id=user.id,
            reason=reason,
            change_details={"role": [prev_role, normalized_role]},
        )
        return user
