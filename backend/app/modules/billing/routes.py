"""Flask REST endpoints for invoices and room electricity meter readings."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.api.pagination import parse_pagination_params
from app.extensions import db
from app.models.payment import RegistrationRestriction
from app.modules.billing.invoice_service import InvoiceService
from app.modules.billing.meter_service import MeterService
from app.modules.billing.schemas import (
    parse_date,
    parse_datetime,
    parse_decimal,
    serialize_invoice,
    serialize_meter_reading,
)
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

billing_blueprint = Blueprint("billing", __name__)


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if payload is None and not request.data:
        return {}
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    return payload


def _int_field(payload: dict, field: str, *, min_value: int = 0) -> int:
    try:
        value = int(payload.pop(field))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be an integer") from error
    if value < min_value:
        raise ValueError(f"{field} must be at least {min_value}")
    return value


def _reason(payload: dict) -> str:
    reason = payload.pop("reason", None)
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required")
    return reason.strip()


@billing_blueprint.get("/api/v1/invoices")
def list_invoices():
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 50))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    actor = get_current_actor()
    items, total = InvoiceService().list_invoices(
        actor=actor,
        status=request.args.get("status"),
        invoice_type=request.args.get("type"),
        student_id=request.args.get("student_id"),
        room_id=request.args.get("room_id"),
        page=page,
        page_size=page_size,
    )
    can_manage = actor is not None and actor.get("role") in {"ADMIN", "MANAGER"}
    invoice_ids = [invoice.id for invoice in items] if can_manage else []
    restricted_invoice_ids = {
        row[0]
        for row in db.session.query(RegistrationRestriction.source_invoice_id)
        .filter(
            RegistrationRestriction.source_invoice_id.in_(invoice_ids),
            RegistrationRestriction.status == "ACTIVE",
        )
        .distinct()
        .all()
    } if invoice_ids else set()
    return jsonify(
        {
            "items": [
                {
                    **serialize_invoice(inv),
                    **({"has_active_restriction": inv.id in restricted_invoice_ids} if can_manage else {}),
                }
                for inv in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@billing_blueprint.post("/api/v1/invoices")
def create_invoice():
    payload = _payload()
    actor = get_current_actor()
    if actor is None:
        from app.security.permissions import UnauthorizedError
        raise UnauthorizedError("Authentication required")
    invoice_type = payload.pop("type", "")
    period_start = parse_date(payload.pop("period_start", None), "period_start")
    period_end = parse_date(payload.pop("period_end", None), "period_end")
    amount = parse_decimal(payload.pop("amount", None), "amount")
    due_at = parse_datetime(payload.pop("due_at", None), "due_at")
    reason = _reason(payload)
    contract_id = payload.pop("contract_id", None)
    student_id = payload.pop("student_id", None)
    room_id = payload.pop("room_id", None)
    billing_month_raw = payload.pop("billing_month", None)
    billing_month = parse_date(billing_month_raw, "billing_month") if billing_month_raw else None
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        invoice = InvoiceService().create_invoice(
            actor=actor,
            invoice_type=invoice_type,
            period_start=period_start,
            period_end=period_end,
            amount=amount,
            due_at=due_at,
            reason=reason,
            contract_id=contract_id,
            student_id=student_id,
            room_id=room_id,
            billing_month=billing_month,
        )
    return jsonify({"invoice": serialize_invoice(invoice)}), 201


@billing_blueprint.post("/api/v1/invoices/<invoice_id>/void")
def void_invoice(invoice_id: str):
    actor = get_current_actor()
    if actor is None:
        from app.security.permissions import UnauthorizedError
        raise UnauthorizedError("Authentication required")
    payload = _payload()
    expected_version = _int_field(payload, "expected_version", min_value=1)
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        invoice = InvoiceService().void_invoice(
            actor=actor,
            invoice_id=invoice_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"invoice": serialize_invoice(invoice)})


@billing_blueprint.post("/api/v1/invoices/<invoice_id>/adjust")
def adjust_invoice(invoice_id: str):
    actor = get_current_actor()
    if actor is None:
        from app.security.permissions import UnauthorizedError
        raise UnauthorizedError("Authentication required")
    payload = _payload()
    kind = payload.pop("kind", "")
    amount = parse_decimal(payload.pop("amount", None), "amount")
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        adjustment = InvoiceService().adjust_invoice(
            actor=actor,
            invoice_id=invoice_id,
            kind=kind,
            amount=amount,
            reason=reason,
        )
    return jsonify(
        {
            "adjustment": (
                {
                    "id": str(adjustment.id),
                    "invoice_id": str(adjustment.invoice_id) if adjustment.invoice_id else None,
                    "contract_id": str(adjustment.contract_id),
                    "kind": adjustment.kind,
                    "amount": str(adjustment.amount),
                    "status": adjustment.status,
                    "reason": adjustment.reason,
                }
                if adjustment is not None
                else None
            )
        }
    ), 201


@billing_blueprint.post("/api/v1/rooms/<room_id>/meter-readings")
def record_meter_reading(room_id: str):
    actor = get_current_actor()
    if actor is None:
        from app.security.permissions import UnauthorizedError
        raise UnauthorizedError("Authentication required")
    payload = _payload()
    stay_period_id = payload.pop("stay_period_id", None)
    if not stay_period_id:
        raise ValueError("stay_period_id is required")
    billing_month = parse_date(payload.pop("billing_month", None), "billing_month")
    start_kwh = _int_field(payload, "start_kwh", min_value=0)
    end_kwh = _int_field(payload, "end_kwh", min_value=0)
    due_at = parse_datetime(payload.pop("due_at", None), "due_at")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        reading, invoice = MeterService().record_meter_reading(
            actor=actor,
            room_id=room_id,
            stay_period_id=stay_period_id,
            billing_month=billing_month,
            start_kwh=start_kwh,
            end_kwh=end_kwh,
            due_at=due_at,
        )
    return jsonify(
        {
            "meter_reading": serialize_meter_reading(reading),
            "invoice": serialize_invoice(invoice),
        }
    ), 201


@billing_blueprint.get("/api/v1/rooms/<room_id>/meter-readings")
def list_meter_readings(room_id: str):
    if "page" in request.args or "page_size" in request.args:
        pagination = parse_pagination_params(request.args)
        readings, total = MeterService().list_meter_readings(
            actor=get_current_actor(), room_id=room_id,
            page=pagination.page, page_size=pagination.page_size,
        )
        return jsonify({
            "items": [serialize_meter_reading(r) for r in readings],
            "total": total, "page": pagination.page, "page_size": pagination.page_size,
        })
    readings = MeterService().list_meter_readings(actor=get_current_actor(), room_id=room_id)
    return jsonify({"items": [serialize_meter_reading(r) for r in readings]})
