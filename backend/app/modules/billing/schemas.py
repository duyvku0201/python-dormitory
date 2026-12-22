"""Input parsing and serialization helpers for billing endpoints."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any


def parse_date(value: Any, field: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO date") from error


def parse_datetime(value: Any, field: str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO datetime")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO datetime") from error
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def parse_decimal(value: Any, field: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a decimal number") from error


def serialize_invoice(invoice: Any) -> dict[str, Any]:
    return {
        "id": str(invoice.id),
        "contract_id": str(invoice.contract_id) if invoice.contract_id else None,
        "student_id": str(invoice.student_id) if invoice.student_id else None,
        "room_id": str(invoice.room_id) if invoice.room_id else None,
        "type": invoice.type,
        "period_start": invoice.period_start.isoformat(),
        "period_end": invoice.period_end.isoformat(),
        "billing_month": invoice.billing_month.isoformat() if invoice.billing_month else None,
        "amount": str(invoice.amount),
        "status": invoice.status,
        "due_at": invoice.due_at.isoformat() if invoice.due_at else None,
        "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
        "version_id": invoice.version_id,
    }


def serialize_meter_reading(reading: Any) -> dict[str, Any]:
    return {
        "id": str(reading.id),
        "room_id": str(reading.room_id),
        "invoice_id": str(reading.invoice_id),
        "billing_month": reading.billing_month.isoformat(),
        "start_kwh": reading.start_kwh,
        "end_kwh": reading.end_kwh,
        "unit_price": str(reading.unit_price),
        "recorded_by": str(reading.recorded_by),
        "created_at": reading.created_at.isoformat() if reading.created_at else None,
    }
