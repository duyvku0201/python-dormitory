"""Reusable request payload and query parameter validation helpers."""

from __future__ import annotations

from datetime import date
from typing import Any
import uuid

from flask import request


def require_json_object(*, allow_empty: bool = False) -> dict[str, Any]:
    """Parse and return a JSON object from the current Flask request."""
    payload = request.get_json(silent=True)
    if payload is None and not request.data and allow_empty:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return dict(payload)


def require_no_unknown_fields(payload: dict[str, Any]) -> None:
    """Reject unexpected keys left in a parsed request payload."""
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")


def parse_positive_int(
    value: Any,
    field_name: str,
    *,
    default: int | None = None,
    maximum: int | None = None,
) -> int:
    """Parse a positive integer (> 0), optionally bounded by a maximum."""
    if value is None or value == "":
        if default is not None:
            return default
        raise ValueError(f"{field_name} is required")
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field_name} must be an integer") from error
    if parsed < 1:
        raise ValueError(f"{field_name} must be positive")
    if maximum is not None and parsed > maximum:
        raise ValueError(f"{field_name} must not exceed {maximum}")
    return parsed


def parse_uuid(value: Any, field_name: str) -> str:
    """Validate and return a canonical UUID string."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a valid UUID")
    try:
        return str(uuid.UUID(value.strip()))
    except ValueError as error:
        raise ValueError(f"{field_name} must be a valid UUID") from error


def parse_iso_date(value: str | None, field_name: str) -> date | None:
    """Parse an optional YYYY-MM-DD date string."""
    if value is None or not str(value).strip():
        return None
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as error:
        raise ValueError(f"{field_name} must be a valid ISO date (YYYY-MM-DD)") from error


def parse_expected_version(
    payload: dict[str, Any],
    field_name: str = "expected_version",
) -> int:
    """Pop and validate a positive optimistic-locking version number."""
    return parse_positive_int(payload.pop(field_name, None), field_name)


def require_reason(payload: dict[str, Any], field_name: str = "reason") -> str:
    """Pop and validate a non-empty audit reason string."""
    raw = payload.pop(field_name, None)
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"{field_name} is required")
    return raw.strip()

