"""Flask REST endpoints for announcements."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.announcements.schemas import serialize_announcement
from app.modules.announcements.service import AnnouncementService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

announcements_blueprint = Blueprint("announcements", __name__)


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


def _pagination() -> tuple[int, int]:
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be positive and page_size must be between 1 and 100")
    return page, page_size


@announcements_blueprint.get("/api/v1/announcements")
def list_announcements():
    actor = _require_actor()
    if "page" in request.args or "page_size" in request.args:
        page, page_size = _pagination()
        items, total = AnnouncementService().list_announcements_page(
            actor=actor, status=request.args.get("status"), page=page, page_size=page_size
        )
        return jsonify({"items": items, "total": total, "page": page, "page_size": page_size})
    items = AnnouncementService().list_announcements(
        actor=actor,
        status=request.args.get("status"),
    )
    return jsonify({"items": items})


@announcements_blueprint.post("/api/v1/announcements")
def create_announcement():
    actor = _require_actor()
    payload = _payload()
    title = payload.pop("title", "")
    body = payload.pop("body", "")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        ann = AnnouncementService().create_announcement(actor=actor, title=title, body=body)
    return jsonify({"announcement": serialize_announcement(ann)}), 201


@announcements_blueprint.post("/api/v1/announcements/<announcement_id>/publish")
def publish_announcement(announcement_id: str):
    actor = _require_actor()
    with UnitOfWork():
        ann = AnnouncementService().publish_announcement(actor=actor, announcement_id=announcement_id)
    return jsonify({"announcement": serialize_announcement(ann)})


@announcements_blueprint.post("/api/v1/announcements/<announcement_id>/archive")
def archive_announcement(announcement_id: str):
    actor = _require_actor()
    with UnitOfWork():
        ann = AnnouncementService().archive_announcement(actor=actor, announcement_id=announcement_id)
    return jsonify({"announcement": serialize_announcement(ann)})


@announcements_blueprint.post("/api/v1/announcements/<announcement_id>/read")
def mark_announcement_read(announcement_id: str):
    actor = _require_actor()
    with UnitOfWork():
        marker = AnnouncementService().mark_read(actor=actor, announcement_id=announcement_id)
    return jsonify(
        {
            "announcement_id": str(marker.announcement_id),
            "student_id": str(marker.student_id),
            "read_at": marker.read_at.isoformat() if marker.read_at else None,
        }
    )
