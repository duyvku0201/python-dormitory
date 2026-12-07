"""Pure Decimal billing calculation helpers."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

MONEY_QUANT = Decimal("0.01")


def round_money(value: Decimal | int | str) -> Decimal:
    """Round monetary amount to 2 decimal places using ROUND_HALF_UP."""
    return Decimal(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def calculate_rent_per_student(room_total_price: Decimal, max_capacity: int) -> Decimal:
    """Rent per student = room-period total divided by max capacity."""
    if max_capacity <= 0:
        raise ValueError("max_capacity must be positive")
    total = Decimal(room_total_price)
    if total < 0:
        raise ValueError("room_total_price cannot be negative")
    return round_money(total / Decimal(max_capacity))


def calculate_electricity_amount(start_kwh: int, end_kwh: int, unit_price: Decimal) -> Decimal:
    """Room monthly electricity = (end_kwh - start_kwh) * unit_price."""
    if start_kwh < 0:
        raise ValueError("start_kwh cannot be negative")
    if end_kwh < start_kwh:
        raise ValueError("end_kwh must be greater than or equal to start_kwh")
    price = Decimal(unit_price)
    if price < 0:
        raise ValueError("unit_price cannot be negative")
    return round_money(Decimal(end_kwh - start_kwh) * price)


def normalize_billing_month(value: date) -> date:
    """Normalize any date to the first day of its calendar month."""
    return date(value.year, value.month, 1)


def month_date_range(billing_month: date) -> tuple[date, date]:
    """Return inclusive (first_day, last_day) for the given billing month."""
    normalized = normalize_billing_month(billing_month)
    last_day = calendar.monthrange(normalized.year, normalized.month)[1]
    return normalized, date(normalized.year, normalized.month, last_day)
