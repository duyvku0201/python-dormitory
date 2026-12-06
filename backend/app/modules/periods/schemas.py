"""Validation and response serialization for stay periods and tariffs."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any


_PERIOD_FIELDS = frozenset(
    {"name", "starts_on", "ends_on", "room_total_price", "water_fee_per_student", "status"}
)
_PERIOD_STATUSES = frozenset({"DRAFT", "OPEN", "CLOSED"})


def _parse_date(value: Any, field: str) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO date") from error


def _parse_amount(value: Any, field: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a non-negative amount")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field} must be a non-negative amount") from error
    if not amount.is_finite() or amount < 0 or amount > Decimal("9999999999.99"):
        raise ValueError(f"{field} must be a non-negative amount within Numeric(12, 2)")
    if amount.as_tuple().exponent < -2:
        raise ValueError(f"{field} must have at most two decimal places")
    return amount.quantize(Decimal("0.01"))


def validate_period_payload(
    data: dict[str, Any],
    *,
    partial: bool = False,
) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    unknown = set(data) - _PERIOD_FIELDS
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    required = _PERIOD_FIELDS - {"status"} if not partial else set()
    missing = required - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")

    result = dict(data)
    if "name" in result:
        name = result["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
            raise ValueError("name must be a non-empty string of at most 100 characters")
        result["name"] = name.strip()
    for field in ("starts_on", "ends_on"):
        if field in result:
            result[field] = _parse_date(result[field], field)
    for field in ("room_total_price", "water_fee_per_student"):
        if field in result:
            result[field] = _parse_amount(result[field], field)
    if "status" in result:
        status = result["status"]
        if not isinstance(status, str) or status.strip().upper() not in _PERIOD_STATUSES:
            raise ValueError(f"status must be one of {', '.join(sorted(_PERIOD_STATUSES))}")
        result["status"] = status.strip().upper()
    if "starts_on" in result and "ends_on" in result and result["ends_on"] <= result["starts_on"]:
        raise ValueError("ends_on must be after starts_on")
    if not partial:
        result.setdefault("status", "DRAFT")
    return result


def validate_tariff_payload(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    unknown = set(data) - {"effective_month", "unit_price"}
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    missing = {"effective_month", "unit_price"} - set(data)
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(sorted(missing))}")
    effective_month = _parse_date(data["effective_month"], "effective_month")
    if effective_month.day != 1:
        raise ValueError("effective_month must be the first day of a month")
    return {
        "effective_month": effective_month,
        "unit_price": _parse_amount(data["unit_price"], "unit_price"),
    }


def serialize_period(period: Any) -> dict[str, Any]:
    return {
        "id": str(period.id),
        "name": period.name,
        "starts_on": period.starts_on.isoformat(),
        "ends_on": period.ends_on.isoformat(),
        "status": period.status,
        "room_total_price": str(period.room_total_price),
        "water_fee_per_student": str(period.water_fee_per_student),
    }


def serialize_tariff(tariff: Any) -> dict[str, Any]:
    return {
        "id": str(tariff.id),
        "stay_period_id": str(tariff.stay_period_id),
        "effective_month": tariff.effective_month.isoformat(),
        "unit_price": str(tariff.unit_price),
    }
