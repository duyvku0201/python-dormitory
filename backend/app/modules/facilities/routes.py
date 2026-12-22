"""Flask endpoints for facility hierarchy management."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models.facility import Zone
from app.modules.facilities.schemas import serialize_floor, serialize_room, serialize_zone
from app.modules.facilities.service import FacilityService
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

facilities_blueprint = Blueprint("facilities", __name__, url_prefix="/api/v1")


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _pagination() -> tuple[int, int]:
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be positive and page_size must be between 1 and 100")
    return page, page_size


def _with_pagination(items, total: int, page: int, page_size: int):
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _floor_details(items):
    zone_ids = {item.zone_id for item in items}
    zones = {
        zone.id: zone
        for zone in db.session.query(Zone).filter(Zone.id.in_(zone_ids)).all()
    } if zone_ids else {}
    return [
        {
            **serialize_floor(item),
            "zone_code": zones[item.zone_id].code,
            "zone_name": zones[item.zone_id].name,
        }
        for item in items
    ]


def _reason(payload: dict) -> str | None:
    reason = payload.pop("reason", None)
    if reason is not None and (not isinstance(reason, str) or not reason.strip()):
        raise ValueError("reason must be a non-empty string")
    return reason.strip() if reason else None


@facilities_blueprint.get("/zones")
def list_zones():
    actor = get_current_actor()
    page, page_size = _pagination()
    items, total = FacilityService().list_zones(
        actor=actor,
        search=request.args.get("search"),
        status=request.args.get("status"),
        page=page,
        page_size=page_size,
    )
    return jsonify(_with_pagination([serialize_zone(item) for item in items], total, page, page_size))


@facilities_blueprint.post("/zones")
def create_zone():
    actor = get_current_actor()
    with UnitOfWork():
        zone = FacilityService().create_zone(actor=actor, data=_payload())
    return jsonify({"zone": serialize_zone(zone)}), 201


@facilities_blueprint.get("/zones/<zone_id>")
def get_zone(zone_id: str):
    zone = FacilityService().get_zone(actor=get_current_actor(), zone_id=zone_id)
    return jsonify({"zone": serialize_zone(zone)})


@facilities_blueprint.patch("/zones/<zone_id>")
def update_zone(zone_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        zone = FacilityService().update_zone(
            actor=get_current_actor(), zone_id=zone_id, data=payload, reason=reason
        )
    return jsonify({"zone": serialize_zone(zone)})


@facilities_blueprint.delete("/zones/<zone_id>")
def delete_zone(zone_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        zone = FacilityService().delete_zone(
            actor=get_current_actor(), zone_id=zone_id, reason=reason
        )
    return jsonify({"zone": serialize_zone(zone)})


@facilities_blueprint.post("/zones/<zone_id>/restore")
def restore_zone(zone_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        zone = FacilityService().restore_zone(
            actor=get_current_actor(), zone_id=zone_id, reason=reason
        )
    return jsonify({"zone": serialize_zone(zone)})


@facilities_blueprint.get("/zones/<zone_id>/floors")
def list_zone_floors(zone_id: str):
    actor = get_current_actor()
    page, page_size = _pagination()
    items, total = FacilityService().list_floors(
        actor=actor,
        zone_id=zone_id,
        search=request.args.get("search"),
        status=request.args.get("status"),
        page=page,
        page_size=page_size,
    )
    return jsonify(_with_pagination(_floor_details(items), total, page, page_size))


@facilities_blueprint.post("/zones/<zone_id>/floors")
def create_floor(zone_id: str):
    with UnitOfWork():
        floor = FacilityService().create_floor(
            actor=get_current_actor(), zone_id=zone_id, data=_payload()
        )
    return jsonify({"floor": serialize_floor(floor)}), 201


@facilities_blueprint.get("/floors")
def list_floors():
    actor = get_current_actor()
    page, page_size = _pagination()
    items, total = FacilityService().list_floors(
        actor=actor,
        zone_id=request.args.get("zone_id"),
        search=request.args.get("search"),
        status=request.args.get("status"),
        page=page,
        page_size=page_size,
    )
    return jsonify(_with_pagination(_floor_details(items), total, page, page_size))


@facilities_blueprint.get("/floors/<floor_id>")
def get_floor(floor_id: str):
    floor = FacilityService().get_floor(actor=get_current_actor(), floor_id=floor_id)
    return jsonify({"floor": serialize_floor(floor)})


@facilities_blueprint.patch("/floors/<floor_id>")
def update_floor(floor_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        floor = FacilityService().update_floor(
            actor=get_current_actor(), floor_id=floor_id, data=payload, reason=reason
        )
    return jsonify({"floor": serialize_floor(floor)})


@facilities_blueprint.delete("/floors/<floor_id>")
def delete_floor(floor_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        floor = FacilityService().delete_floor(
            actor=get_current_actor(), floor_id=floor_id, reason=reason
        )
    return jsonify({"floor": serialize_floor(floor)})


@facilities_blueprint.post("/floors/<floor_id>/restore")
def restore_floor(floor_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        floor = FacilityService().restore_floor(
            actor=get_current_actor(), floor_id=floor_id, reason=reason
        )
    return jsonify({"floor": serialize_floor(floor)})


@facilities_blueprint.get("/floors/<floor_id>/rooms")
def list_floor_rooms(floor_id: str):
    actor = get_current_actor()
    page, page_size = _pagination()
    service = FacilityService()
    items, total = service.list_rooms(
        actor=actor,
        floor_id=floor_id,
        search=request.args.get("search"),
        capacity=_optional_int("capacity"),
        operational_status=request.args.get("operational_status"),
        page=page,
        page_size=page_size,
    )
    details = [service.get_room_details(actor=actor, room_id=item.id) for item in items]
    return jsonify(_with_pagination(details, total, page, page_size))


@facilities_blueprint.post("/floors/<floor_id>/rooms")
def create_room(floor_id: str):
    service = FacilityService()
    with UnitOfWork():
        room = service.create_room(
            actor=get_current_actor(), floor_id=floor_id, data=_payload()
        )
        details = service.get_room_details(actor=get_current_actor(), room_id=room.id)
    return jsonify({"room": details}), 201


def _optional_int(field: str) -> int | None:
    value = request.args.get(field)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{field} must be an integer") from error


@facilities_blueprint.get("/rooms")
def list_rooms():
    actor = get_current_actor()
    page, page_size = _pagination()
    service = FacilityService()
    items, total = service.list_rooms(
        actor=actor,
        floor_id=request.args.get("floor_id"),
        zone_id=request.args.get("zone_id"),
        search=request.args.get("search"),
        capacity=_optional_int("capacity"),
        operational_status=request.args.get("operational_status"),
        page=page,
        page_size=page_size,
    )
    details = [service.get_room_details(actor=actor, room_id=item.id) for item in items]
    return jsonify(_with_pagination(details, total, page, page_size))


@facilities_blueprint.get("/rooms/<room_id>")
def get_room(room_id: str):
    details = FacilityService().get_room_details(
        actor=get_current_actor(), room_id=room_id
    )
    return jsonify({"room": details})


@facilities_blueprint.patch("/rooms/<room_id>")
def update_room(room_id: str):
    payload = _payload()
    try:
        expected_version = int(payload.pop("expected_version"))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("expected_version must be an integer") from error
    reason = _reason(payload)
    service = FacilityService()
    with UnitOfWork():
        room = service.update_room(
            actor=get_current_actor(),
            room_id=room_id,
            expected_version=expected_version,
            data=payload,
            reason=reason,
        )
        details = service.get_room_details(actor=get_current_actor(), room_id=room.id)
    return jsonify({"room": details})


@facilities_blueprint.delete("/rooms/<room_id>")
def delete_room(room_id: str):
    payload = _payload()
    try:
        expected_version = int(payload.pop("expected_version"))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("expected_version must be an integer") from error
    reason = _reason(payload)
    service = FacilityService()
    with UnitOfWork():
        room = service.delete_room(
            actor=get_current_actor(),
            room_id=room_id,
            expected_version=expected_version,
            reason=reason,
        )
        details = serialize_room(
            room,
            occupancy=service.repo.count_active_stays(room.id),
            parent_active=False,
        )
    return jsonify({"room": details})


@facilities_blueprint.post("/rooms/<room_id>/restore")
def restore_room(room_id: str):
    payload = _payload()
    try:
        expected_version = int(payload.pop("expected_version"))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("expected_version must be an integer") from error
    reason = _reason(payload)
    service = FacilityService()
    with UnitOfWork():
        room = service.restore_room(
            actor=get_current_actor(),
            room_id=room_id,
            expected_version=expected_version,
            reason=reason,
        )
        details = service.get_room_details(actor=get_current_actor(), room_id=room.id)
    return jsonify({"room": details})
