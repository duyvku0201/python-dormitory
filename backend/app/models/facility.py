"""Zones, floors, and rooms."""

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKey, VersionedMixin, soft_delete_check, uuid_fk


class Zone(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "zones"
    __table_args__ = (
        UniqueConstraint("code", name="uq_zones_code"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_zones_status"),
        Index("ix_zones_status", "status"),
        soft_delete_check("ck_zones_soft_delete_metadata"),
    )

    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gender_designation: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")


class Floor(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "floors"
    __table_args__ = (
        UniqueConstraint("zone_id", "code", name="uq_floors_zone_code"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_floors_status"),
        ForeignKeyConstraint(["zone_id"], ["zones.id"], ondelete="RESTRICT"),
        Index("ix_floors_status", "status"),
        soft_delete_check("ck_floors_soft_delete_metadata"),
    )

    zone_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gender_designation: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")


class Room(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, VersionedMixin, Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("floor_id", "code", name="uq_rooms_floor_code"),
        CheckConstraint("capacity IN (4, 6, 8)", name="ck_rooms_capacity"),
        CheckConstraint(
            "operational_status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')",
            name="ck_rooms_operational_status",
        ),
        ForeignKeyConstraint(["floor_id"], ["floors.id"], ondelete="RESTRICT"),
        Index("ix_rooms_operational_status", "operational_status"),
        Index("ix_rooms_floor_operational_status", "floor_id", "operational_status"),
        soft_delete_check("ck_rooms_soft_delete_metadata"),
    )

    floor_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    capacity: Mapped[int] = mapped_column(nullable=False)
    gender_designation: Mapped[str | None] = mapped_column(String(16))
    operational_status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
