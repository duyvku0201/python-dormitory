"""Flask REST endpoints for payments, financial adjustments, and restrictions."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.payments.restriction_service import RestrictionService
from app.modules.payments.schemas import (
    parse_datetime,
    parse_decimal,
    serialize_adjustment,
    serialize_payment_event,
    serialize_restriction,
)
from app.modules.payments.service import PaymentService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

payments_blueprint = Blueprint("payments", __name__)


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


@payments_blueprint.post("/api/v1/invoices/<invoice_id>/record-payment")
def record_payment(invoice_id: str):
    actor = _require_actor()
    payload = _payload()
    expected_version = _int_field(payload, "expected_version")
    paid_at = parse_datetime(payload.pop("paid_at", None), "paid_at")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        event, invoice = PaymentService().record_payment(
            actor=actor,
            invoice_id=invoice_id,
            expected_version=expected_version,
            paid_at=paid_at,
        )
    return jsonify(
        {
            "payment": serialize_payment_event(event),
            "invoice": {
                "id": str(invoice.id),
                "status": invoice.status,
                "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
                "version_id": invoice.version_id,
            },
        }
    ), 201


@payments_blueprint.post("/api/v1/invoices/<invoice_id>/release-restrictions")
def release_restrictions(invoice_id: str):
    actor = _require_actor()
    payload = _payload()
    reason = _reason(payload)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        released = RestrictionService().release_restrictions_for_invoice(
            actor=actor,
            invoice_id=invoice_id,
            reason=reason,
        )
    return jsonify({"items": [serialize_restriction(r) for r in released]})


@payments_blueprint.get("/api/v1/restrictions")
def list_restrictions():
    paginated = "page" in request.args or "page_size" in request.args
    try:
        page = int(request.args.get("page", 1)) if paginated else None
        page_size = int(request.args.get("page_size", 20))
    except ValueError as error:
        raise ValueError("page and page_size must be integers") from error
    result = RestrictionService().list_restrictions(
        actor=get_current_actor(),
        status=request.args.get("status"),
        student_id=request.args.get("student_id"),
        invoice_id=request.args.get("invoice_id"),
        page=page,
        page_size=page_size,
    )
    if paginated:
        items, total = result
        return jsonify({
            "items": [serialize_restriction(r) for r in items],
            "total": total, "page": page, "page_size": page_size,
        })
    return jsonify({"items": [serialize_restriction(r) for r in result]})


@payments_blueprint.post("/api/v1/contracts/<contract_id>/financial-adjustments")
def create_financial_adjustment(contract_id: str):
    actor = _require_actor()
    payload = _payload()
    kind = payload.pop("kind", "")
    amount = parse_decimal(payload.pop("amount", None), "amount")
    reason = _reason(payload)
    invoice_id = payload.pop("invoice_id", None)
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        adj = PaymentService().create_contract_adjustment(
            actor=actor,
            contract_id=contract_id,
            kind=kind,
            amount=amount,
            reason=reason,
            invoice_id=invoice_id,
        )
    return jsonify({"adjustment": serialize_adjustment(adj) if adj is not None else None}), 201


@payments_blueprint.post("/api/v1/financial-adjustments/<adjustment_id>/settle")
def settle_financial_adjustment(adjustment_id: str):
    actor = _require_actor()
    payload = _payload()
    settled_at = parse_datetime(payload.pop("settled_at", None), "settled_at")
    if payload:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(payload))}")
    with UnitOfWork():
        adj = PaymentService().settle_adjustment(
            actor=actor,
            adjustment_id=adjustment_id,
            settled_at=settled_at,
        )
    return jsonify({"adjustment": serialize_adjustment(adj)})
