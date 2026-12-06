"""Consistent, safe JSON error responses for the API."""

import uuid

from flask import Flask, current_app, jsonify
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException


def _error_response(code: str, message: str, status: int, details: dict | None = None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), status


def register_error_handlers(app: Flask) -> None:
    from app.modules.auth.service import ConflictError
    from app.security.permissions import ForbiddenError, UnauthorizedError
    from app.services.restore import RestoreError
    from app.services.soft_delete import SoftDeleteError
    from app.services.unit_of_work import OptimisticLockError

    @app.errorhandler(UnauthorizedError)
    def handle_unauthorized(error: UnauthorizedError):
        return _error_response("unauthorized", str(error) or "Authentication required", 401)

    @app.errorhandler(ForbiddenError)
    def handle_forbidden(error: ForbiddenError):
        return _error_response("forbidden", str(error) or "Insufficient permissions", 403)

    @app.errorhandler(OptimisticLockError)
    @app.errorhandler(SoftDeleteError)
    @app.errorhandler(RestoreError)
    @app.errorhandler(ConflictError)
    def handle_conflict(error: Exception):
        return _error_response("conflict", str(error), 409)

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_error: IntegrityError):
        return _error_response("conflict", "Resource conflicts with existing data", 409)

    @app.errorhandler(LookupError)
    def handle_lookup(error: LookupError):
        return _error_response("not_found", str(error) or "Resource not found", 404)

    @app.errorhandler(ValueError)
    def handle_value_error(error: ValueError):
        return _error_response("validation_error", str(error), 400)

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        status = error.code or 500
        code_map = {
            400: ("bad_request", "Bad request"),
            401: ("unauthorized", "Authentication required"),
            403: ("forbidden", "Insufficient permissions"),
            404: ("not_found", "Resource not found"),
            405: ("method_not_allowed", "Method not allowed"),
            415: ("unsupported_media_type", "Unsupported media type"),
            422: ("unprocessable_entity", "Unprocessable entity"),
        }
        code, default_msg = code_map.get(status, ("http_error", "Request could not be processed"))
        return _error_response(code, default_msg, status)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        request_id = str(uuid.uuid4())
        current_app.logger.error("Unhandled exception request_id=%s", request_id, exc_info=error)
        return _error_response(
            "internal_error",
            "An unexpected error occurred",
            500,
            {"request_id": request_id},
        )
