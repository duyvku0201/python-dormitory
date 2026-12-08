"""Request correlation ID context and response header middleware."""

from __future__ import annotations

import re
import uuid

from flask import Flask, g, has_request_context, request

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def get_request_id() -> str:
    """Return the active request ID or generate a fresh UUID4."""
    if has_request_context():
        existing = getattr(g, "request_id", None)
        if isinstance(existing, str) and existing:
            return existing
        generated = str(uuid.uuid4())
        g.request_id = generated
        return generated
    return str(uuid.uuid4())


def _resolve_request_id(raw: str | None) -> str:
    if isinstance(raw, str) and _VALID_REQUEST_ID.match(raw):
        return raw
    return str(uuid.uuid4())


def init_request_context(app: Flask) -> None:
    """Attach a validated request ID to every request and response."""

    @app.before_request
    def _assign_request_id():
        g.request_id = _resolve_request_id(request.headers.get(REQUEST_ID_HEADER))

    @app.after_request
    def _attach_request_id_header(response):
        response.headers[REQUEST_ID_HEADER] = get_request_id()
        return response

