"""Flask REST endpoints for version history, snapshot restore, and audit events."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.history.schemas import serialize_audit_event, serialize_version
from app.modules.history.service import HistoryService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

history_blueprint = Blueprint("history", __name__)


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _require_actor() -> dict:
    actor = get_current_actor()
    if actor is None:
        raise UnauthorizedError("Authentication required")
    return actor


def _int_field(payload: dict, field: str) -> int:
    try:
        value = int(payload.pop(field))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be an integer") from error
    if value < 1:
        raise ValueError(f"{field} must be positive")
    return value


def _reason(payload: dict) -> str:
    reason = payload.pop("reason", None)
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required")
    return reason.strip()


def _pagination_args() -> tuple[int, int] | None:
    if "page" not in request.args and "page_size" not in request.args:
        return None
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 50))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be positive and page_size must be between 1 and 100")
    return page, page_size


@history_blueprint.get("/api/v1/history/<entity_type>/<entity_id>/versions")
def list_versions(entity_type: str, entity_id: str):
    actor = _require_actor()
    pagination = _pagination_args()
    result = HistoryService().list_versions(
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        page=pagination[0] if pagination else None,
        page_size=pagination[1] if pagination else None,
    )
    if pagination is None:
        return jsonify({"items": [serialize_version(v) for v in result]})
    items, total, current_version = result
    return jsonify(
        {
            "items": [serialize_version(v) for v in items],
            "total": total,
            "page": pagination[0],
            "page_size": pagination[1],
            "current_version": current_version,
        }
    )


@history_blueprint.get("/api/v1/history/<entity_type>/<entity_id>/versions/<int:version_no>")
def get_version(entity_type: str, entity_id: str, version_no: int):
    actor = _require_actor()
    entry = HistoryService().get_version(
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        version_no=version_no,
    )
    return jsonify({"version": serialize_version(entry)})


@history_blueprint.post("/api/v1/history/<entity_type>/<entity_id>/restore")
def restore_version(entity_type: str, entity_id: str):
    actor = _require_actor()
    payload = _payload()
    version_no = _int_field(payload, "version_no")
    expected_version = _int_field(payload, "expected_version")
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        entity = HistoryService().restore_version(
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            version_no=version_no,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify(
        {
            "entity_type": entity_type.upper(),
            "entity_id": str(entity.id),
            "version_id": entity.version_id,
        }
    )


@history_blueprint.get("/api/v1/audit-events")
def list_audit_events():
    actor = _require_actor()
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 50))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    items, total = HistoryService().list_audit_events(
        actor=actor,
        entity_type=request.args.get("entity_type"),
        record_id=request.args.get("record_id"),
        actor_id=request.args.get("actor_id"),
        action=request.args.get("action"),
        page=page,
        page_size=page_size,
    )
    return jsonify(
        {
            "items": [serialize_audit_event(e) for e in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )
