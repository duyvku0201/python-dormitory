"""Invoices, meter readings, and captured room residents."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKeyConstraint, Index, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey, VersionedMixin, uuid_fk


class Invoice(UUIDPrimaryKey, TimestampMixin, VersionedMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("(student_id IS NOT NULL) <> (room_id IS NOT NULL)", name="ck_invoices_single_owner"),
        CheckConstraint(
            "(type = 'ELECTRICITY' AND room_id IS NOT NULL) "
            "OR (type <> 'ELECTRICITY' AND student_id IS NOT NULL)",
            name="ck_invoices_electricity_room_owner",
        ),
        CheckConstraint("amount >= 0", name="ck_invoices_amount_nonnegative"),
        CheckConstraint(
            "(status = 'PAID' AND paid_at IS NOT NULL) OR (status <> 'PAID' AND paid_at IS NULL)",
            name="ck_invoices_paid_at_matches_status",
        ),
        CheckConstraint("period_end >= period_start", name="ck_invoices_period_order"),
        Index("ix_invoices_student_status", "student_id", "status"),
        Index("ix_invoices_room_status", "room_id", "status"),
        Index("ix_invoices_due_at", "due_at"),
        Index("ix_invoices_status_due_at", "status", "due_at"),
        Index("ix_invoices_period_start", "period_start"),
        UniqueConstraint("room_id", "billing_month", "type", name="uq_invoices_room_month_type"),
    )

    contract_id: Mapped[object | None] = uuid_fk("contracts.id", nullable=True)
    student_id: Mapped[object | None] = uuid_fk("students.id", nullable=True)
    room_id: Mapped[object | None] = uuid_fk("rooms.id", nullable=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    billing_month: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="UNPAID")
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MeterReading(UUIDPrimaryKey, Base):
    __tablename__ = "meter_readings"
    __table_args__ = (
        UniqueConstraint("room_id", "billing_month", name="uq_meter_readings_room_month"),
        UniqueConstraint("invoice_id", name="uq_meter_readings_invoice"),
        CheckConstraint("start_kwh >= 0", name="ck_meter_readings_start_nonnegative"),
        CheckConstraint("end_kwh >= start_kwh", name="ck_meter_readings_end_after_start"),
        CheckConstraint("unit_price >= 0", name="ck_meter_readings_price_nonnegative"),
        ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="RESTRICT"),
    )

    room_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    invoice_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    billing_month: Mapped[date] = mapped_column(Date, nullable=False)
    start_kwh: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_kwh: Mapped[int] = mapped_column(BigInteger, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    recorded_by: Mapped[object] = uuid_fk("user_accounts.id")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class BillResident(UUIDPrimaryKey, Base):
    __tablename__ = "bill_residents"
    __table_args__ = (
        UniqueConstraint("invoice_id", "student_id", name="uq_bill_residents_invoice_student"),
        ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["room_stay_id"], ["room_stays.id"], ondelete="RESTRICT"),
        Index("ix_bill_residents_student", "student_id"),
    )

    invoice_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    student_id: Mapped[object] = uuid_fk("students.id")
    room_stay_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
