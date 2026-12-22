"""Flask endpoints for student applications and manager approval."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.applications.schemas import (
    serialize_application,
    serialize_contract,
    serialize_invoice,
)
from app.modules.applications.service import ApplicationService
from app.modules.facilities.service import FacilityService
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

applications_blueprint = Blueprint(
    "applications", __name__, url_prefix="/api/v1/applications"
)


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _expected_version(payload: dict) -> int:
    try:
        value = int(payload.pop("expected_version"))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("expected_version must be an integer") from error
    if value < 1:
        raise ValueError("expected_version must be positive")
    return value


def _reason(payload: dict, *, required: bool = True) -> str | None:
    reason = payload.pop("reason", None)
    if reason is None and not required:
        return None
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required")
    return reason.strip()


def _pagination() -> tuple[int, int]:
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be positive and page_size must be between 1 and 100")
    return page, page_size


@applications_blueprint.get("")
def list_applications():
    page, page_size = _pagination()
    service = ApplicationService()
    items, total = service.list_applications(
        actor=get_current_actor(),
        status=request.args.get("status"),
        page=page,
        page_size=page_size,
    )
    period_names = service.period_names(items)
    students = service.student_summaries(items)
    return jsonify(
        {
            "items": [
                {
                    **serialize_application(item),
                    "stay_period_name": period_names.get(item.stay_period_id),
                    "student": students.get(item.student_id),
                }
                for item in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@applications_blueprint.post("")
def create_application():
    with UnitOfWork():
        application = ApplicationService().create_application(
            actor=get_current_actor(), data=_payload()
        )
    return jsonify({"application": serialize_application(application)}), 201


@applications_blueprint.get("/<application_id>")
def get_application(application_id: str):
    application = ApplicationService().get_application(
        actor=get_current_actor(), application_id=application_id
    )
    return jsonify({"application": serialize_application(application)})


@applications_blueprint.post("/<application_id>/review")
def review_application(application_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    with UnitOfWork():
        application = ApplicationService().review_application(
            actor=get_current_actor(),
            application_id=application_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"application": serialize_application(application)})


@applications_blueprint.post("/<application_id>/reject")
def reject_application(application_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    with UnitOfWork():
        application = ApplicationService().reject_application(
            actor=get_current_actor(),
            application_id=application_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"application": serialize_application(application)})


@applications_blueprint.post("/<application_id>/cancel")
def cancel_application(application_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload, required=False)
    with UnitOfWork():
        application = ApplicationService().cancel_application(
            actor=get_current_actor(),
            application_id=application_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"application": serialize_application(application)})


@applications_blueprint.get("/<application_id>/room-options")
def application_room_options(application_id: str):
    actor = get_current_actor()
    service = ApplicationService()
    paged = "page" in request.args or "page_size" in request.args
    if paged:
        page, page_size = _pagination()
        rooms, total = service.room_options(
            actor=actor, application_id=application_id, page=page, page_size=page_size
        )
    else:
        rooms = service.room_options(actor=actor, application_id=application_id)
    facility_service = FacilityService(
        repo=service.facility_repo,
        session=service.session,
    )
    items = []
    for room in rooms:
        hierarchy = service.facility_repo.get_room_hierarchy(room.id)
        if hierarchy is None:
            raise LookupError("Room hierarchy not found")
        _, floor, zone = hierarchy
        item = facility_service.get_room_details(actor=actor, room_id=room.id)
        item.update({
            "floor_code": floor.code,
            "zone_code": zone.code,
            "effective_gender_designation": (
                room.gender_designation or floor.gender_designation or zone.gender_designation
            ),
        })
        items.append(item)
    result = {"items": items}
    if paged:
        result.update(total=total, page=page, page_size=page_size)
    return jsonify(result)


@applications_blueprint.post("/<application_id>/approve")
def approve_application(application_id: str):
    payload = _payload()
    expected_version = _expected_version(payload)
    reason = _reason(payload)
    room_id = payload.pop("room_id", None)
    due_at = payload.pop("due_at", None)
    if not room_id:
        raise ValueError("room_id is required")
    if not due_at:
        raise ValueError("due_at is required")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        application, contract, invoices = ApplicationService().approve_application(
            actor=get_current_actor(),
            application_id=application_id,
            expected_version=expected_version,
            room_id=room_id,
            due_at=due_at,
            reason=reason,
        )
    return (
        jsonify(
            {
                "application": serialize_application(application),
                "contract": serialize_contract(contract),
                "invoices": [serialize_invoice(invoice) for invoice in invoices],
            }
        ),
        200,
    )
