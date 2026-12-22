"""Monetary and electricity billing calculations with explicit Decimal rounding.

Rounding & precision policy
---------------------------
- All currency columns in PostgreSQL use ``Numeric(12, 2)`` (max ``9999999999.99``).
- Calculations use :class:`decimal.Decimal` arithmetic exclusively (never binary
  ``float``) and quantize final currency values to two decimal places
  (``Decimal("0.01")``) using :data:`decimal.ROUND_HALF_UP`.
  - ``RENT`` per student = ``room_total_price / max_capacity`` (rounded ``HALF_UP``).
  - ``WATER`` per student = fixed ``water_fee_per_student`` (rounded ``HALF_UP``).
  - ``ELECTRICITY`` room invoice = ``(end_kwh - start_kwh) * unit_price``
    (rounded ``HALF_UP``). Zero consumption yields ``Decimal("0.00")``.
- ``max_capacity`` must be one of the supported dormitory room sizes: 4, 6, or 8.

Resident overlap policy
-----------------------
- A billing month represents the closed calendar date range ``[month_start, month_end]``.
- A room stay represents the half-open occupancy/reservation interval
  ``[starts_on, ends_on)``, where ``ends_on is None`` denotes an ongoing stay
  (``RESERVED`` or ``OCCUPIED``).
- Overlap holds iff ``starts_on <= month_end`` AND
  ``(ends_on is None or ends_on > month_start)``.
  - A stay ending ON ``month_start`` has zero days in that month (excluded).
  - A stay starting ON ``month_end`` has one day in that month (included).
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

MONEY_QUANT = Decimal("0.01")
ROUNDING_MODE = ROUND_HALF_UP
MAX_MONEY = Decimal("9999999999.99")
SUPPORTED_CAPACITIES = frozenset({4, 6, 8})


def _to_decimal(value: Any, field: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a valid non-negative decimal amount")
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field} must be a valid non-negative decimal amount") from error
    if not amount.is_finite():
        raise ValueError(f"{field} must be a finite decimal amount")
    return amount


def quantize_money(value: Decimal | int | str, field: str = "amount") -> Decimal:
    """Validate and quantize a non-negative monetary amount to ``Numeric(12, 2)``."""
    amount = _to_decimal(value, field)
    if amount < 0:
        raise ValueError(f"{field} must be a non-negative amount")
    quantized = amount.quantize(MONEY_QUANT, rounding=ROUNDING_MODE)
    if quantized > MAX_MONEY:
        raise ValueError(f"{field} exceeds Numeric(12, 2) maximum")
    return quantized


def calculate_rent_per_student(
    room_total_price: Decimal | int | str,
    max_capacity: int,
) -> Decimal:
    """Compute per-student period rent = common room total / max capacity (HALF_UP)."""
    if (
        isinstance(max_capacity, bool)
        or not isinstance(max_capacity, int)
        or max_capacity not in SUPPORTED_CAPACITIES
    ):
        raise ValueError("max_capacity must be one of 4, 6, or 8")
    total = _to_decimal(room_total_price, "room_total_price")
    if total < 0:
        raise ValueError("room_total_price must be a non-negative amount")
    return quantize_money(total / Decimal(max_capacity), "room_total_price")


def calculate_water_fee_per_student(
    water_fee_per_student: Decimal | int | str,
) -> Decimal:
    """Validate and round the fixed per-student water fee for a stay period."""
    return quantize_money(water_fee_per_student, "water_fee_per_student")


def calculate_electricity_amount(
    start_kwh: int,
    end_kwh: int,
    unit_price: Decimal | int | str,
) -> tuple[int, Decimal]:
    """Compute ``(usage_kwh, room_invoice_amount)`` from integer meter readings."""
    if isinstance(start_kwh, bool) or not isinstance(start_kwh, int) or start_kwh < 0:
        raise ValueError("start_kwh must be a non-negative integer")
    if isinstance(end_kwh, bool) or not isinstance(end_kwh, int) or end_kwh < 0:
        raise ValueError("end_kwh must be a non-negative integer")
    if end_kwh < start_kwh:
        raise ValueError("end_kwh must be greater than or equal to start_kwh")
    rate = _to_decimal(unit_price, "unit_price")
    if rate < 0:
        raise ValueError("unit_price must be a non-negative amount")
    usage_kwh = end_kwh - start_kwh
    amount = quantize_money(Decimal(usage_kwh) * rate, "amount")
    return usage_kwh, amount


def month_bounds(billing_month: date) -> tuple[date, date]:
    """Return ``(first_day, last_day)`` for a calendar month date with ``day == 1``."""
    if not isinstance(billing_month, date):
        raise ValueError("billing_month must be an ISO date")
    if billing_month.day != 1:
        raise ValueError("billing_month must be the first day of a month")
    last_day = calendar.monthrange(billing_month.year, billing_month.month)[1]
    return billing_month, date(billing_month.year, billing_month.month, last_day)


def room_stay_overlaps_month(
    starts_on: date,
    ends_on: date | None,
    billing_month: date,
) -> bool:
    """Return True if half-open stay ``[starts_on, ends_on)`` overlaps ``billing_month``."""
    month_start, month_end = month_bounds(billing_month)
    return starts_on <= month_end and (ends_on is None or ends_on > month_start)
