"""Session management, CSRF protection, and CORS allowlist helpers."""

from __future__ import annotations

import hmac
import os
import secrets
from datetime import timedelta
from typing import Any

from flask import Flask, current_app, make_response, request, session

from app.security.permissions import ForbiddenError

SESSION_USER_ID_KEY = "actor_id"
SESSION_ROLE_KEY = "actor_role"
CSRF_TOKEN_KEY = "csrf_token"
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _parse_allowed_origins(app: Flask) -> list[str]:
    configured = app.config.get("CORS_ALLOWED_ORIGINS")
    if isinstance(configured, (list, tuple, set)):
        return [str(o).strip().rstrip("/") for o in configured if str(o).strip()]
    raw = os.environ.get("FRONTEND_ORIGIN", "")
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def configure_session_security(app: Flask) -> None:
    """Apply secure cookie, CORS allowlist, and CSRF protection."""
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("SESSION_COOKIE_SECURE", app.config.get("ENV_NAME") == "production")
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", timedelta(hours=8))
    app.config.setdefault("CSRF_ENABLED", not app.testing)
    app.config.setdefault("AUTH_VERIFY_DB_SESSION", not app.testing)

    @app.before_request
    def _handle_preflight_and_csrf():
        if request.method == "OPTIONS":
            return make_response("", 204)

        if (
            app.config.get("CSRF_ENABLED", True)
            and request.method in _MUTATING_METHODS
            and session.get(SESSION_USER_ID_KEY)
        ):
            expected = session.get(CSRF_TOKEN_KEY)
            provided = request.headers.get("X-CSRF-Token")
            if not expected or not provided or not hmac.compare_digest(str(expected), str(provided)):
                raise ForbiddenError("Invalid or missing CSRF token")
        return None

    @app.after_request
    def _apply_cors_headers(response):
        origin = (request.headers.get("Origin") or "").rstrip("/")
        allowed = _parse_allowed_origins(app)
        if origin and origin in allowed:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRF-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS"
            response.headers.add("Vary", "Origin")
        return response


def set_session_actor(user_id: Any, role: str) -> str:
    """Store authenticated actor identity and CSRF token in server-signed Flask session."""
    session.clear()
    session.permanent = True
    csrf_token = secrets.token_urlsafe(32)
    session[SESSION_USER_ID_KEY] = str(user_id)
    session[SESSION_ROLE_KEY] = role
    session[CSRF_TOKEN_KEY] = csrf_token
    return csrf_token


def clear_session_actor() -> None:
    """Clear the current session."""
    session.clear()


def get_current_actor() -> dict[str, Any] | None:
    """Return the authenticated actor from session, re-validating DB state when enabled."""
    actor_id = session.get(SESSION_USER_ID_KEY)
    role = session.get(SESSION_ROLE_KEY)
    if not actor_id or not role:
        return None

    if current_app and current_app.config.get("AUTH_VERIFY_DB_SESSION", False):
        from app.extensions import db
        from app.models.account import UserAccount

        user = db.session.get(UserAccount, actor_id)
        if user is None or user.is_deleted or user.status != "ACTIVE":
            session.clear()
            return None
        return {"id": str(user.id), "role": user.role}

    return {"id": actor_id, "role": role}
