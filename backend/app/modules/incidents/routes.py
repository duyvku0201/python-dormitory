"""Flask REST endpoints for incidents."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.incidents.schemas import serialize_incident, serialize_incident_event
from app.modules.incidents.service import IncidentService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

incidents_blueprint = Blueprint("incidents", __name__)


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


@incidents_blueprint.get("/api/v1/incidents")
def list_incidents():
    actor = _require_actor()
    if "page" in request.args or "page_size" in request.args:
        page, page_size = _pagination()
        items, total = IncidentService().list_incidents_page(
            actor=actor, status=request.args.get("status"), page=page, page_size=page_size
        )
        return jsonify({
            "items": [serialize_incident(i) for i in items],
            "total": total, "page": page, "page_size": page_size,
        })
    items = IncidentService().list_incidents(
        actor=actor,
        status=request.args.get("status"),
    )
    return jsonify({"items": [serialize_incident(i) for i in items]})


@incidents_blueprint.post("/api/v1/incidents")
def create_incident():
    actor = _require_actor()
    payload = _payload()
    description = payload.pop("description", "")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        incident = IncidentService().create_incident(actor=actor, description=description)
    return jsonify({"incident": serialize_incident(incident)}), 201


@incidents_blueprint.get("/api/v1/incidents/<incident_id>")
def get_incident(incident_id: str):
    actor = _require_actor()
    incident, events = IncidentService().get_incident(actor=actor, incident_id=incident_id)
    return jsonify(
        {
            "incident": serialize_incident(incident),
            "events": [serialize_incident_event(e) for e in events],
        }
    )


@incidents_blueprint.post("/api/v1/incidents/<incident_id>/transition")
def transition_incident(incident_id: str):
    actor = _require_actor()
    payload = _payload()
    to_status = payload.pop("to_status", "")
    note = payload.pop("note", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        incident = IncidentService().transition_incident(
            actor=actor,
            incident_id=incident_id,
            to_status=to_status,
            note=note,
        )
    return jsonify({"incident": serialize_incident(incident)})


@incidents_blueprint.post("/api/v1/incidents/<incident_id>/close")
def close_incident(incident_id: str):
    actor = _require_actor()
    payload = _payload()
    note = payload.pop("note", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        incident = IncidentService().close_incident(
            actor=actor,
            incident_id=incident_id,
            note=note,
        )
    return jsonify({"incident": serialize_incident(incident)})
