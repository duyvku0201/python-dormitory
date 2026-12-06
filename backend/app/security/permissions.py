"""RBAC and resource-ownership authorization helpers."""

from __future__ import annotations

import uuid
from typing import Any, Iterable

ROLE_ADMIN = "ADMIN"
ROLE_MANAGER = "MANAGER"
ROLE_STUDENT = "STUDENT"
ALL_ROLES = frozenset({ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT})


class UnauthorizedError(PermissionError):
    """Raised when no authenticated actor is present (HTTP 401)."""

    status_code = 401
    code = "unauthorized"


class ForbiddenError(PermissionError):
    """Raised when an authenticated actor lacks permission (HTTP 403)."""

    status_code = 403
    code = "forbidden"


def _normalize_id(value: Any) -> str:
    raw = str(value)
    try:
        return str(uuid.UUID(raw))
    except ValueError:
        return raw


def require_authenticated(actor: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure an authenticated actor with a valid role is present."""
    if not actor or not actor.get("id") or actor.get("role") not in ALL_ROLES:
        raise UnauthorizedError("Authentication required")
    return actor


def require_roles(actor: dict[str, Any] | None, allowed_roles: Iterable[str]) -> dict[str, Any]:
    """Ensure the actor has one of the allowed roles."""
    verified = require_authenticated(actor)
    if verified.get("role") not in set(allowed_roles):
        raise ForbiddenError("Insufficient permissions")
    return verified


def require_owner_or_roles(
    actor: dict[str, Any] | None,
    owner_id: Any,
    privileged_roles: Iterable[str] = (ROLE_ADMIN, ROLE_MANAGER),
) -> dict[str, Any]:
    """Allow access if actor is the resource owner or holds a privileged role."""
    verified = require_authenticated(actor)
    if verified.get("role") in set(privileged_roles):
        return verified
    if owner_id is None or _normalize_id(verified.get("id")) != _normalize_id(owner_id):
        raise ForbiddenError("You do not have permission to access this resource")
    return verified
