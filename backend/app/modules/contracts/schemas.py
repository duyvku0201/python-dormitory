"""Contract and transfer request serialization and input parsing."""

from __future__ import annotations

from datetime import date
from typing import Any


def parse_date(value: Any, field: str) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO date") from error


def serialize_transfer(transfer: Any) -> dict[str, Any]:
    return {
        "id": str(transfer.id),
        "contract_id": str(transfer.contract_id),
        "from_room_id": str(transfer.from_room_id),
        "to_room_id": str(transfer.to_room_id),
        "status": transfer.status,
        "reason": transfer.reason,
        "decision_reason": transfer.decision_reason,
        "requested_by": str(transfer.requested_by),
        "decided_by": str(transfer.decided_by) if transfer.decided_by else None,
        "decided_at": transfer.decided_at.isoformat() if transfer.decided_at else None,
        "created_at": transfer.created_at.isoformat() if transfer.created_at else None,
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
        "end_reason": contract.end_reason,
        "version_id": contract.version_id,
    }
