"""SQL aggregate queries for the admin/manager dashboard summary."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice
from app.models.payment import PaymentEvent

ZERO_MONEY = Decimal("0.00")


def _to_money(value: Any) -> Decimal:
    if value is None:
        return ZERO_MONEY
    return Decimal(str(value)).quantize(Decimal("0.01"))


def get_dashboard_summary(
    session: Session,
    *,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """Compute approved MVP dashboard metrics with aggregate SQL queries."""
    effective_as_of = as_of or datetime.now(timezone.utc)

    # 1. Unique students with an ACTIVE contract OR a RESERVED room stay.
    student_count_stmt = (
        select(func.count(func.distinct(Contract.student_id)))
        .select_from(Contract)
        .outerjoin(
            RoomStay,
            and_(RoomStay.contract_id == Contract.id, RoomStay.status == "RESERVED"),
        )
        .where(or_(Contract.status == "ACTIVE", RoomStay.id.is_not(None)))
    )
    student_count = int(session.execute(student_count_stmt).scalar_one() or 0)

    # 2. Occupancy & room availability across active, non-maintenance, non-deleted hierarchy.
    active_stay_counts = (
        select(
            RoomStay.room_id.label("room_id"),
            func.count(RoomStay.id).label("used_beds"),
        )
        .where(RoomStay.status.in_(("RESERVED", "OCCUPIED")))
        .group_by(RoomStay.room_id)
        .subquery()
    )

    used_expr = func.coalesce(active_stay_counts.c.used_beds, 0)
    room_agg_stmt = (
        select(
            func.coalesce(func.sum(Room.capacity), 0).label("total_capacity"),
            func.coalesce(func.sum(used_expr), 0).label("occupied_beds"),
            func.coalesce(
                func.sum(case((Room.capacity > used_expr, 1), else_=0)),
                0,
            ).label("available_rooms"),
        )
        .select_from(Room)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Zone, Zone.id == Floor.zone_id)
        .outerjoin(active_stay_counts, active_stay_counts.c.room_id == Room.id)
        .where(
            Room.is_deleted.is_(False),
            Floor.is_deleted.is_(False),
            Zone.is_deleted.is_(False),
            Room.operational_status == "ACTIVE",
        )
    )
    room_row = session.execute(room_agg_stmt).one()
    total_capacity = int(room_row.total_capacity or 0)
    occupied_beds = int(room_row.occupied_beds or 0)
    available_rooms = int(room_row.available_rooms or 0)
    occupancy_rate = round(occupied_beds / total_capacity, 4) if total_capacity > 0 else 0.0

    # Maintenance rooms counted separately (excluding soft-deleted hierarchy).
    maintenance_stmt = (
        select(func.count(Room.id))
        .select_from(Room)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Zone, Zone.id == Floor.zone_id)
        .where(
            Room.is_deleted.is_(False),
            Floor.is_deleted.is_(False),
            Zone.is_deleted.is_(False),
            Room.operational_status == "MAINTENANCE",
        )
    )
    maintenance_rooms = int(session.execute(maintenance_stmt).scalar_one() or 0)

    # 3. Payment status buckets: PAID, UNPAID, OVERDUE (VOID excluded).
    bucket_expr = case(
        (Invoice.status == "PAID", "PAID"),
        (
            or_(
                Invoice.status == "OVERDUE",
                and_(Invoice.status == "UNPAID", Invoice.due_at < effective_as_of),
            ),
            "OVERDUE",
        ),
        (Invoice.status == "UNPAID", "UNPAID"),
        else_=None,
    ).label("bucket")

    invoice_stmt = (
        select(
            bucket_expr,
            func.count(Invoice.id).label("cnt"),
            func.coalesce(func.sum(Invoice.amount), 0).label("amt"),
        )
        .where(Invoice.status.in_(("PAID", "UNPAID", "OVERDUE")))
        .group_by(bucket_expr)
    )

    payment_status: dict[str, dict[str, Any]] = {
        "PAID": {"count": 0, "amount": ZERO_MONEY},
        "UNPAID": {"count": 0, "amount": ZERO_MONEY},
        "OVERDUE": {"count": 0, "amount": ZERO_MONEY},
    }
    for row in session.execute(invoice_stmt).all():
        if row.bucket in payment_status:
            payment_status[row.bucket] = {
                "count": int(row.cnt or 0),
                "amount": _to_money(row.amt),
            }

    # 4. Gross cash collected from PaymentEvent in [from_dt, to_dt].
    collected_stmt = select(func.coalesce(func.sum(PaymentEvent.amount), 0))
    if from_dt is not None:
        collected_stmt = collected_stmt.where(PaymentEvent.paid_at >= from_dt)
    if to_dt is not None:
        collected_stmt = collected_stmt.where(PaymentEvent.paid_at <= to_dt)
    total_collected = _to_money(session.execute(collected_stmt).scalar_one())

    return {
        "student_count": student_count,
        "occupied_beds": occupied_beds,
        "total_capacity": total_capacity,
        "occupancy_rate": occupancy_rate,
        "available_rooms": available_rooms,
        "maintenance_rooms": maintenance_rooms,
        "payment_status": payment_status,
        "total_collected": total_collected,
    }
