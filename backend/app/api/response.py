"""Standardized JSON response helpers for /api/v1."""

from __future__ import annotations

import math
from typing import Any

from flask import jsonify


def json_response(data: Any, status: int = 200):
    """Return a JSON response with explicit HTTP status."""
    return jsonify(data), status


def paginated_response(
    items: list[Any],
    *,
    total: int,
    page: int,
    page_size: int,
    status: int = 200,
):
    """Return a consistent paginated collection envelope."""
    total_pages = math.ceil(total / page_size) if page_size > 0 and total > 0 else 0
    return (
        jsonify(
            {
                "items": items,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
            }
        ),
        status,
    )


def error_response(
    code: str,
    message: str,
    status: int,
    details: dict[str, Any] | None = None,
):
    """Return the canonical API error envelope."""
    return (
        jsonify(
            {
                "error": {
                    "code": code,
                    "message": message,
                    "details": details or {},
                }
            }
        ),
        status,
    )

