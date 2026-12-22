"""Flask endpoints for invoices, meter readings, electricity bills, and adjustments."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.billing.invoice_service import InvoiceService
from app.modules.billing.meter_service import MeterService
from app.modules.billing.repository import BillingRepository
from app.modules.billing.schemas import (
    parse_billing_month,
    parse_due_at,
    parse_expected_version,
    parse_reason,
    serialize_bill_resident,
    serialize_financial_adjustment,
    serialize_invoice,
    serialize_meter_reading,
    validate_adjustment_payload,
)
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    require_authenticated,
    require_roles,
)
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

billing_blueprint = Blueprint("billing", __name__, url_prefix="/api/v1")
_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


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


def _optional_billing_month():
    raw = request.args.get("billing_month")
    return parse_billing_month(raw) if raw else None


@billing_blueprint.get("/invoices")
def list_invoices():
    actor = require_authenticated(get_current_actor())
    page, page_size = _pagination()
    overdue_only = request.args.get("overdue", "").strip().lower() in {"1", "true", "yes"}
    repo = BillingRepository()
    items, total = InvoiceService(repo=repo).list_invoices(
        actor=actor,
        student_id=request.args.get("student_id"),
        room_id=request.args.get("room_id"),
        contract_id=request.args.get("contract_id"),
        invoice_type=request.args.get("type"),
        status=request.args.get("status"),
        billing_month=_optional_billing_month(),
        overdue_only=overdue_only,
        page=page,
        page_size=page_size,
    )
    return jsonify(
        {
            "items": [serialize_invoice(item) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@billing_blueprint.post("/invoices")
def create_invoice():
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    with UnitOfWork():
        invoice = InvoiceService().create_invoice(
            actor=actor,
            data=_payload(),
        )
    return jsonify({"invoice": serialize_invoice(invoice)}), 201


@billing_blueprint.get("/invoices/<invoice_id>")
def get_invoice(invoice_id: str):
    actor = require_authenticated(get_current_actor())
    repo = BillingRepository()
    invoice = InvoiceService(repo=repo).get_invoice(
        actor=actor,
        invoice_id=invoice_id,
    )
    meter_reading = None
    residents = None
    if invoice.type == "ELECTRICITY":
        meter_reading = repo.get_meter_reading_by_invoice(invoice.id)
        residents = repo.list_bill_residents(invoice.id)
    return jsonify(
        {
            "invoice": serialize_invoice(
                invoice,
                meter_reading=meter_reading,
                residents=residents,
            )
        }
    )


@billing_blueprint.post("/invoices/<invoice_id>/void")
def void_invoice(invoice_id: str):
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    payload = _payload()
    expected_version = parse_expected_version(payload.pop("expected_version", None))
    reason = parse_reason(payload.pop("reason", None), required=True)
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


@billing_blueprint.post("/invoices/<invoice_id>/adjust")
def adjust_invoice(invoice_id: str):
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    values = validate_adjustment_payload(_payload(), require_expected_version=True)
    with UnitOfWork():
        adjustment = InvoiceService().adjust_invoice(
            actor=actor,
            invoice_id=invoice_id,
            expected_version=values["expected_version"],
            kind=values["kind"],
            amount=values["amount"],
            reason=values["reason"],
        )
    return jsonify({"adjustment": serialize_financial_adjustment(adjustment)}), 201


@billing_blueprint.post("/contracts/<contract_id>/financial-adjustments")
def create_contract_adjustment(contract_id: str):
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    values = validate_adjustment_payload(_payload(), require_expected_version=False)
    with UnitOfWork():
        adjustment = InvoiceService().create_contract_adjustment(
            actor=actor,
            contract_id=contract_id,
            kind=values["kind"],
            amount=values["amount"],
            reason=values["reason"],
            invoice_id=values.get("invoice_id"),
        )
    return jsonify({"adjustment": serialize_financial_adjustment(adjustment)}), 201


@billing_blueprint.post("/financial-adjustments/<adjustment_id>/settle")
def settle_financial_adjustment(adjustment_id: str):
    actor = require_roles(get_current_actor(), {ROLE_MANAGER})
    payload = _payload()
    unknown = set(payload) - {"settled_at"}
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    settled_at = (
        parse_due_at(payload["settled_at"], "settled_at")
        if payload.get("settled_at") is not None
        else None
    )
    with UnitOfWork():
        adjustment = InvoiceService().settle_adjustment(
            actor=actor,
            adjustment_id=adjustment_id,
            settled_at=settled_at,
        )
    return jsonify({"adjustment": serialize_financial_adjustment(adjustment)})


@billing_blueprint.post("/rooms/<room_id>/meter-readings")
def record_meter_reading(room_id: str):
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    with UnitOfWork():
        invoice, reading, residents = MeterService().record_meter_reading(
            actor=actor,
            room_id=room_id,
            data=_payload(),
        )
    return (
        jsonify(
            {
                "invoice": serialize_invoice(invoice),
                "meter_reading": serialize_meter_reading(reading),
                "residents": [serialize_bill_resident(r) for r in residents],
            }
        ),
        201,
    )


@billing_blueprint.get("/rooms/<room_id>/meter-readings")
def list_room_meter_readings(room_id: str):
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    page, page_size = _pagination()
    items, total = MeterService().list_meter_readings(
        actor=actor,
        room_id=room_id,
        billing_month=_optional_billing_month(),
        page=page,
        page_size=page_size,
    )
    return jsonify(
        {
            "items": [serialize_meter_reading(item) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )


@billing_blueprint.get("/electricity-bills")
def list_electricity_bills():
    actor = require_roles(get_current_actor(), _MANAGER_ROLES)
    page, page_size = _pagination()
    repo = BillingRepository()
    items, total = InvoiceService(repo=repo).list_invoices(
        actor=actor,
        room_id=request.args.get("room_id"),
        invoice_type="ELECTRICITY",
        status=request.args.get("status"),
        billing_month=_optional_billing_month(),
        page=page,
        page_size=page_size,
    )
    invoice_ids = [item.id for item in items]
    readings_by_invoice = repo.list_meter_readings_for_invoices(invoice_ids)
    residents_by_invoice = repo.list_bill_residents_for_invoices(invoice_ids)
    return jsonify(
        {
            "items": [
                serialize_invoice(
                    item,
                    meter_reading=readings_by_invoice.get(item.id),
                    residents=residents_by_invoice.get(item.id, []),
                )
                for item in items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    )
