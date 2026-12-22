"""Serialization helpers for dashboard summary responses."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def _format_money(value: Any) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01')):.2f}"


def serialize_dashboard_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """Serialize dashboard summary metrics to JSON-safe primitives."""
    payment_status = summary["payment_status"]
    return {
        "student_count": int(summary["student_count"]),
        "occupied_beds": int(summary["occupied_beds"]),
        "total_capacity": int(summary["total_capacity"]),
        "occupancy_rate": float(summary["occupancy_rate"]),
        "available_rooms": int(summary["available_rooms"]),
        "maintenance_rooms": int(summary["maintenance_rooms"]),
        "payment_status": {
            bucket: {
                "count": int(payment_status[bucket]["count"]),
                "amount": _format_money(payment_status[bucket]["amount"]),
            }
            for bucket in ("PAID", "UNPAID", "OVERDUE")
        },
        "total_collected": _format_money(summary["total_collected"]),
        "period": summary["period"],
    }
