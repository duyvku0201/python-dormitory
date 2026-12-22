"""Flask endpoints for stay periods and electricity tariffs."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.periods.schemas import serialize_period, serialize_tariff
from app.modules.periods.service import PeriodService
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

periods_blueprint = Blueprint("periods", __name__, url_prefix="/api/v1/periods")


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _reason(payload: dict) -> str | None:
    reason = payload.pop("reason", None)
    if reason is not None and (not isinstance(reason, str) or not reason.strip()):
        raise ValueError("reason must be a non-empty string")
    return reason.strip() if reason else None


def _pagination() -> tuple[int, int]:
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    if page < 1 or not 1 <= page_size <= 100:
        raise ValueError("page must be positive and page_size must be between 1 and 100")
    return page, page_size


@periods_blueprint.get("")
def list_periods():
    actor = get_current_actor()
    page, page_size = _pagination()
    items, total = PeriodService().list_periods(
        actor=actor,
        search=request.args.get("search"),
        status=request.args.get("status"),
        page=page,
        page_size=page_size,
    )
    return jsonify(
        {
            "items": [serialize_period(item) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@periods_blueprint.post("")
def create_period():
    with UnitOfWork():
        period = PeriodService().create_period(
            actor=get_current_actor(), data=_payload()
        )
    return jsonify({"period": serialize_period(period)}), 201


@periods_blueprint.get("/registration-open")
def registration_open_periods():
    page, page_size = _pagination()
    eligible = request.args.get("eligible", "false").lower()
    if eligible not in {"true", "false"}:
        raise ValueError("eligible must be true or false")
    items, total = PeriodService().list_registration_open(
        actor=get_current_actor(), page=page, page_size=page_size, eligible=eligible == "true"
    )
    return jsonify({
        "items": [serialize_period(item) for item in items],
        "total": total, "page": page, "page_size": page_size,
    })


@periods_blueprint.get("/<period_id>")
def get_period(period_id: str):
    period = PeriodService().get_period(
        actor=get_current_actor(), period_id=period_id
    )
    return jsonify({"period": serialize_period(period)})


@periods_blueprint.patch("/<period_id>")
def update_period(period_id: str):
    payload = _payload()
    reason = _reason(payload)
    with UnitOfWork():
        period = PeriodService().update_period(
            actor=get_current_actor(),
            period_id=period_id,
            data=payload,
            reason=reason,
        )
    return jsonify({"period": serialize_period(period)})


@periods_blueprint.get("/<period_id>/tariffs")
def list_tariffs(period_id: str):
    if "page" in request.args or "page_size" in request.args:
        page, page_size = _pagination()
        items, total = PeriodService().list_tariffs(
            actor=get_current_actor(), period_id=period_id, page=page, page_size=page_size
        )
        return jsonify({
            "items": [serialize_tariff(item) for item in items],
            "total": total, "page": page, "page_size": page_size,
        })
    items = PeriodService().list_tariffs(
        actor=get_current_actor(), period_id=period_id
    )
    return jsonify({"items": [serialize_tariff(item) for item in items]})


@periods_blueprint.post("/<period_id>/tariffs")
def create_tariff(period_id: str):
    with UnitOfWork():
        tariff = PeriodService().create_tariff(
            actor=get_current_actor(), period_id=period_id, data=_payload()
        )
    return jsonify({"tariff": serialize_tariff(tariff)}), 201
