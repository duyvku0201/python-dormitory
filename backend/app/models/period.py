"""Stay periods and effective electricity tariffs."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKeyConstraint, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey, uuid_fk


class StayPeriod(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "stay_periods"
    __table_args__ = (
        CheckConstraint("ends_on > starts_on", name="ck_stay_periods_date_order"),
        CheckConstraint("room_total_price >= 0", name="ck_stay_periods_room_price_nonnegative"),
        CheckConstraint("water_fee_per_student >= 0", name="ck_stay_periods_water_fee_nonnegative"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="DRAFT")
    room_total_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    water_fee_per_student: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_by: Mapped[object] = uuid_fk("user_accounts.id")


class ElectricityTariff(UUIDPrimaryKey, Base):
    __tablename__ = "electricity_tariffs"
    __table_args__ = (
        UniqueConstraint("stay_period_id", "effective_month", name="uq_tariffs_period_month"),
        CheckConstraint("unit_price >= 0", name="ck_tariffs_price_nonnegative"),
        ForeignKeyConstraint(["stay_period_id"], ["stay_periods.id"], ondelete="RESTRICT"),
    )

    stay_period_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    effective_month: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[object] = uuid_fk("user_accounts.id")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
