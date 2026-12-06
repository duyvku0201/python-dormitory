"""Contracts and room assignment history."""

from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey, VersionedMixin, uuid_fk


class Contract(UUIDPrimaryKey, TimestampMixin, VersionedMixin, Base):
    __tablename__ = "contracts"
    __table_args__ = (
        ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["stay_period_id"], ["stay_periods.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["current_room_id"], ["rooms.id"], ondelete="RESTRICT"),
        CheckConstraint("ends_on > starts_on", name="ck_contracts_date_order"),
        Index("ix_contracts_student_status", "student_id", "status"),
        Index("ix_contracts_current_room", "current_room_id"),
    )

    application_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    student_id: Mapped[object] = uuid_fk("students.id")
    stay_period_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    current_room_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING_PAYMENT")
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    end_reason: Mapped[str | None] = mapped_column(Text)


class RoomStay(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "room_stays"
    __table_args__ = (
        CheckConstraint("ends_on IS NULL OR ends_on > starts_on", name="ck_room_stays_date_order"),
        CheckConstraint("status IN ('RESERVED', 'OCCUPIED', 'ENDED')", name="ck_room_stays_status"),
        Index(
            "uq_room_stays_active_contract",
            "contract_id",
            unique=True,
            postgresql_where=text("status IN ('RESERVED', 'OCCUPIED')"),
        ),
        Index("ix_room_stays_room", "room_id"),
    )

    contract_id: Mapped[object] = uuid_fk("contracts.id")
    room_id: Mapped[object] = uuid_fk("rooms.id")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[object] = uuid_fk("user_accounts.id")
    ended_by: Mapped[object | None] = uuid_fk("user_accounts.id", nullable=True)
