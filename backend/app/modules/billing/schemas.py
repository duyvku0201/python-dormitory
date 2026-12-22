"""Validation and response serialization for billing endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.billing.calculations import MAX_MONEY

_STUDENT_INVOICE_TYPES = frozenset({"RENT", "WATER", "OTHER"})
_ALL_INVOICE_TYPES = _STUDENT_INVOICE_TYPES | {"ELECTRICITY"}
_INVOICE_STATUSES = frozenset({"UNPAID", "PAID", "VOID"})
_ADJUSTMENT_KINDS = frozenset({"CHARGE", "REFUND"})


def parse_uuid(value: Any, field: str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a valid UUID")
    try:
        return uuid.UUID(value.strip())
    except ValueError as error:
        raise ValueError(f"{field} must be a valid UUID") from error


def parse_date(value: Any, field: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO date") from error


def parse_billing_month(value: Any) -> date:
    parsed = parse_date(value, "billing_month")
    if parsed.day != 1:
        raise ValueError("billing_month must be the first day of a month")
    return parsed


def parse_due_at(value: Any, field: str = "due_at") -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{field} must be an ISO datetime with timezone") from error
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be an ISO datetime with timezone")
    return value


def parse_amount(value: Any, field: str = "amount") -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a non-negative amount")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field} must be a non-negative amount") from error
    if not amount.is_finite() or amount < 0 or amount > MAX_MONEY:
        raise ValueError(f"{field} must be a non-negative amount within Numeric(12, 2)")
    if amount.as_tuple().exponent < -2:
        raise ValueError(f"{field} must have at most two decimal places")
    return amount.quantize(Decimal("0.01"))


def parse_kwh(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def parse_expected_version(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("expected_version must be a positive integer")
    return value


def parse_reason(value: Any, *, required: bool = True) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("reason is required")
    return value.strip()


def validate_invoice_type_filter(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().upper()
    if normalized not in _ALL_INVOICE_TYPES:
        raise ValueError(f"type must be one of {', '.join(sorted(_ALL_INVOICE_TYPES))}")
    return normalized


def validate_invoice_status_filter(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().upper()
    if normalized not in _INVOICE_STATUSES:
        raise ValueError(f"status must be one of {', '.join(sorted(_INVOICE_STATUSES))}")
    return normalized


def validate_invoice_create_payload(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    allowed = {"contract_id", "type", "due_at", "amount", "period_start", "period_end", "reason"}
    unknown = set(data) - allowed
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    missing = {"contract_id", "type", "due_at"} - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")

    raw_type = data["type"]
    if not isinstance(raw_type, str) or not raw_type.strip():
        raise ValueError("type is required")
    invoice_type = raw_type.strip().upper()
    if invoice_type == "ELECTRICITY":
        raise ValueError("ELECTRICITY invoices must be created via the meter-readings endpoint")
    if invoice_type not in _STUDENT_INVOICE_TYPES:
        raise ValueError(
            f"type must be one of {', '.join(sorted(_STUDENT_INVOICE_TYPES))}"
        )

    result: dict[str, Any] = {
        "contract_id": parse_uuid(data["contract_id"], "contract_id"),
        "type": invoice_type,
        "due_at": parse_due_at(data["due_at"]),
        "reason": parse_reason(data.get("reason"), required=(invoice_type == "OTHER")),
    }
    if invoice_type in {"RENT", "WATER"}:
        if "amount" in data:
            raise ValueError(
                f"amount is calculated by the server for {invoice_type} invoices"
            )
    else:
        if "amount" not in data:
            raise ValueError("amount is required for OTHER invoices")
        result["amount"] = parse_amount(data["amount"], "amount")

    if "period_start" in data and data["period_start"] is not None:
        result["period_start"] = parse_date(data["period_start"], "period_start")
    if "period_end" in data and data["period_end"] is not None:
        result["period_end"] = parse_date(data["period_end"], "period_end")
    if (
        "period_start" in result
        and "period_end" in result
        and result["period_end"] < result["period_start"]
    ):
        raise ValueError("period_end must be on or after period_start")
    return result


def validate_meter_reading_payload(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    allowed = {"billing_month", "start_kwh", "end_kwh", "due_at", "stay_period_id", "reason"}
    unknown = set(data) - allowed
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    missing = {"billing_month", "start_kwh", "end_kwh", "due_at"} - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")

    start_kwh = parse_kwh(data["start_kwh"], "start_kwh")
    end_kwh = parse_kwh(data["end_kwh"], "end_kwh")
    if end_kwh < start_kwh:
        raise ValueError("end_kwh must be greater than or equal to start_kwh")

    result: dict[str, Any] = {
        "billing_month": parse_billing_month(data["billing_month"]),
        "start_kwh": start_kwh,
        "end_kwh": end_kwh,
        "due_at": parse_due_at(data["due_at"]),
        "reason": parse_reason(data.get("reason"), required=False),
    }
    if data.get("stay_period_id") is not None:
        result["stay_period_id"] = parse_uuid(data["stay_period_id"], "stay_period_id")
    return result


def validate_adjustment_payload(
    data: dict[str, Any], *, require_expected_version: bool = False
) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    allowed = {"kind", "amount", "reason"}
    if require_expected_version:
        allowed.add("expected_version")
    else:
        allowed.add("invoice_id")
    unknown = set(data) - allowed
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    required = {"kind", "amount", "reason"}
    if require_expected_version:
        required.add("expected_version")
    missing = required - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")

    raw_kind = data["kind"]
    kind = raw_kind.strip().upper() if isinstance(raw_kind, str) else ""
    if kind not in _ADJUSTMENT_KINDS:
        raise ValueError("kind must be CHARGE or REFUND")
    amount = parse_amount(data["amount"], "amount")
    if amount <= 0:
        raise ValueError("amount must be greater than zero")

    result: dict[str, Any] = {
        "kind": kind,
        "amount": amount,
        "reason": parse_reason(data["reason"], required=True),
    }
    if require_expected_version:
        result["expected_version"] = parse_expected_version(data["expected_version"])
    elif data.get("invoice_id") is not None:
        result["invoice_id"] = parse_uuid(data["invoice_id"], "invoice_id")
    return result


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------


def serialize_bill_resident(resident: Any) -> dict[str, Any]:
    """Serialize captured resident overlap without any per-person debt field."""
    return {
        "id": str(resident.id),
        "invoice_id": str(resident.invoice_id),
        "student_id": str(resident.student_id),
        "room_stay_id": str(resident.room_stay_id),
        "created_at": resident.created_at.isoformat() if resident.created_at else None,
    }


def serialize_meter_reading(reading: Any) -> dict[str, Any]:
    return {
        "id": str(reading.id),
        "room_id": str(reading.room_id),
        "invoice_id": str(reading.invoice_id),
        "billing_month": reading.billing_month.isoformat(),
        "start_kwh": reading.start_kwh,
        "end_kwh": reading.end_kwh,
        "usage_kwh": reading.end_kwh - reading.start_kwh,
        "unit_price": str(reading.unit_price),
        "recorded_by": str(reading.recorded_by),
        "created_at": reading.created_at.isoformat() if reading.created_at else None,
    }


def serialize_invoice(
    invoice: Any,
    *,
    meter_reading: Any | None = None,
    residents: list[Any] | None = None,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    is_overdue = invoice.status == "UNPAID" and invoice.due_at is not None and invoice.due_at < now
    payload: dict[str, Any] = {
        "id": str(invoice.id),
        "contract_id": str(invoice.contract_id) if invoice.contract_id else None,
        "student_id": str(invoice.student_id) if invoice.student_id else None,
        "room_id": str(invoice.room_id) if invoice.room_id else None,
        "owner_type": "ROOM" if invoice.room_id is not None else "STUDENT",
        "type": invoice.type,
        "period_start": invoice.period_start.isoformat(),
        "period_end": invoice.period_end.isoformat(),
        "billing_month": invoice.billing_month.isoformat() if invoice.billing_month else None,
        "amount": str(invoice.amount),
        "status": invoice.status,
        "is_overdue": is_overdue,
        "due_at": invoice.due_at.isoformat() if invoice.due_at else None,
        "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
        "version_id": invoice.version_id,
    }
    if meter_reading is not None:
        payload["meter_reading"] = serialize_meter_reading(meter_reading)
    if residents is not None:
        payload["residents"] = [serialize_bill_resident(r) for r in residents]
    return payload


def serialize_financial_adjustment(adjustment: Any) -> dict[str, Any]:
    return {
        "id": str(adjustment.id),
        "invoice_id": str(adjustment.invoice_id) if adjustment.invoice_id else None,
        "contract_id": str(adjustment.contract_id),
        "kind": adjustment.kind,
        "amount": str(adjustment.amount),
        "reason": adjustment.reason,
        "status": adjustment.status,
        "created_by": str(adjustment.created_by),
        "settled_at": adjustment.settled_at.isoformat() if adjustment.settled_at else None,
        "settled_by": str(adjustment.settled_by) if adjustment.settled_by else None,
        "created_at": adjustment.created_at.isoformat() if adjustment.created_at else None,
    }
