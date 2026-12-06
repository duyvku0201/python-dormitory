"""Consistent, safe JSON error responses for the API."""

import uuid

from flask import Flask, current_app, jsonify, request
from werkzeug.exceptions import HTTPException


def _error_response(code: str, message: str, status: int, details: dict | None = None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if error.code == 404:
            return _error_response("not_found", "Resource not found", 404)
        if error.code == 405:
            return _error_response("method_not_allowed", "Method not allowed", 405)
        status = error.code or 500
        return _error_response("http_error", "Request could not be processed", status)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        request_id = str(uuid.uuid4())
        current_app.logger.error("Unhandled exception request_id=%s", request_id)
        return _error_response(
            "internal_error",
            "An unexpected error occurred",
            500,
            {"request_id": request_id},
        )
