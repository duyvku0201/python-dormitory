"""Request/response validation and serialization for auth endpoints."""

from __future__ import annotations

import re
from typing import Any

from flask import Request

from app.security.passwords import validate_password_strength

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_EMAIL_LENGTH = 254


def normalize_email(email: Any) -> str:
    if not isinstance(email, str):
        raise ValueError("Email must be a string")
    return email.strip().lower()


def validate_email(email: Any) -> str:
    normalized = normalize_email(email)
    if not normalized or len(normalized) > MAX_EMAIL_LENGTH or not _EMAIL_RE.match(normalized):
        raise ValueError("Valid email is required")
    return normalized


def parse_json_dict(req: Request) -> dict[str, Any]:
    payload = req.get_json(silent=True)
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def validate_signup_payload(payload: dict[str, Any]) -> tuple[str, str]:
    email = validate_email(payload.get("email", ""))
    password = validate_password_strength(payload.get("password", ""))
    return email, password


def serialize_user(user: Any) -> dict[str, Any]:
    status = getattr(user, "status", "ACTIVE")
    is_deleted = bool(getattr(user, "is_deleted", False))
    return {
        "id": str(user.id),
        "email": user.email_normalized,
        "role": user.role,
        "status": status,
        "is_active": status == "ACTIVE" and not is_deleted,
    }
