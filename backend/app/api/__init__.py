"""Versioned API routes."""

from flask import Blueprint, jsonify


api_blueprint = Blueprint("api_v1", __name__, url_prefix="/api/v1")


@api_blueprint.get("/health")
def health():
    """Return process health without requiring database availability."""
    return jsonify({"status": "ok"}), 200
