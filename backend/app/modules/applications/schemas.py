"""Request validation and response serialization for applications."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def validate_application_payload(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    unknown = set(data) - {"stay_period_id", "desired_capacity"}
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    missing = {"stay_period_id", "desired_capacity"} - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")
    capacity = data["desired_capacity"]
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity not in {4, 6, 8}:
        raise ValueError("desired_capacity must be one of 4, 6, or 8")
    if not data["stay_period_id"]:
        raise ValueError("stay_period_id is required")
    return {
        "stay_period_id": data["stay_period_id"],
        "desired_capacity": capacity,
    }


def parse_due_at(value: Any) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("due_at must be an ISO datetime with timezone") from error
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("due_at must be an ISO datetime with timezone")
    return value


def serialize_application(application: Any) -> dict[str, Any]:
    return {
        "id": str(application.id),
        "student_id": str(application.student_id),
        "stay_period_id": str(application.stay_period_id),
        "desired_capacity": application.desired_capacity,
        "status": application.status,
        "rejection_reason": application.rejection_reason,
        "version_id": application.version_id,
        "submitted_at": application.submitted_at.isoformat()
        if application.submitted_at
        else None,
    }


def serialize_contract(contract: Any) -> dict[str, Any]:
    return {
        "id": str(contract.id),
        "application_id": str(contract.application_id),
        "student_id": str(contract.student_id),
        "stay_period_id": str(contract.stay_period_id),
        "current_room_id": str(contract.current_room_id),
        "status": contract.status,
        "starts_on": contract.starts_on.isoformat(),
        "ends_on": contract.ends_on.isoformat(),
        "version_id": contract.version_id,
    }


def serialize_invoice(invoice: Any) -> dict[str, Any]:
    return {
        "id": str(invoice.id),
        "contract_id": str(invoice.contract_id),
        "student_id": str(invoice.student_id),
        "type": invoice.type,
        "period_start": invoice.period_start.isoformat(),
        "period_end": invoice.period_end.isoformat(),
        "amount": str(invoice.amount),
        "status": invoice.status,
        "due_at": invoice.due_at.isoformat(),
        "version_id": invoice.version_id,
    }
