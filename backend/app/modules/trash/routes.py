"""Flask REST endpoints for soft-deleted master data trash and restore."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.trash.service import TrashService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

trash_blueprint = Blueprint("trash", __name__)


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


@trash_blueprint.get("/api/v1/trash")
def list_trash():
    actor = _require_actor()
    pagination = _pagination_args()
    result = TrashService().list_trash(
        actor=actor,
        entity_type=request.args.get("entity_type"),
        page=pagination[0] if pagination else None,
        page_size=pagination[1] if pagination else None,
    )
    if pagination is None:
        return jsonify({"items": result})
    items, total = result
    return jsonify(
        {"items": items, "total": total, "page": pagination[0], "page_size": pagination[1]}
    )


@trash_blueprint.post("/api/v1/trash/<entity_type>/<record_id>/restore")
def restore_trash_item(entity_type: str, record_id: str):
    actor = _require_actor()
    payload = _payload()
    expected_version_raw = payload.pop("expected_version", None)
    expected_version = None
    if expected_version_raw is not None:
        try:
            expected_version = int(expected_version_raw)
        except (TypeError, ValueError) as error:
            raise ValueError("expected_version must be an integer") from error
    reason = payload.pop("reason", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        entity = TrashService().restore_item(
            actor=actor,
            entity_type=entity_type,
            record_id=record_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify(
        {
            "entity_type": entity_type.upper(),
            "id": str(entity.id),
            "is_deleted": entity.is_deleted,
            "version_id": getattr(entity, "version_id", None),
        }
    )
