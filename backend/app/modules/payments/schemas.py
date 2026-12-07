"""Serialization and parsing helpers for payment and restriction endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any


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


def serialize_payment_event(event: Any) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "invoice_id": str(event.invoice_id),
        "amount": str(event.amount),
        "paid_at": event.paid_at.isoformat() if event.paid_at else None,
        "recorded_by": str(event.recorded_by),
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


def serialize_adjustment(adj: Any) -> dict[str, Any]:
    return {
        "id": str(adj.id),
        "invoice_id": str(adj.invoice_id) if adj.invoice_id else None,
        "contract_id": str(adj.contract_id),
        "kind": adj.kind,
        "amount": str(adj.amount),
        "reason": adj.reason,
        "status": adj.status,
        "created_by": str(adj.created_by),
        "settled_at": adj.settled_at.isoformat() if adj.settled_at else None,
        "settled_by": str(adj.settled_by) if adj.settled_by else None,
        "created_at": adj.created_at.isoformat() if adj.created_at else None,
    }


def serialize_restriction(restriction: Any) -> dict[str, Any]:
    return {
        "id": str(restriction.id),
        "student_id": str(restriction.student_id),
        "source_invoice_id": str(restriction.source_invoice_id),
        "status": restriction.status,
        "created_at": restriction.created_at.isoformat() if restriction.created_at else None,
        "released_at": restriction.released_at.isoformat() if restriction.released_at else None,
        "released_by": str(restriction.released_by) if restriction.released_by else None,
    }
