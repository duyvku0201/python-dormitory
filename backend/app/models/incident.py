"""Incident reports and immutable transition history."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKey, uuid_fk


class Incident(UUIDPrimaryKey, Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('SUBMITTED', 'RECEIVED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="ck_incidents_status",
        ),
        Index("ix_incidents_status_created_at", "status", "created_at"),
    )

    student_id: Mapped[object] = uuid_fk("students.id")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SUBMITTED")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class IncidentEvent(UUIDPrimaryKey, Base):
    __tablename__ = "incident_events"
    __table_args__ = (
        ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="RESTRICT"),
        Index("ix_incident_events_incident", "incident_id"),
    )

    incident_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_id: Mapped[object] = uuid_fk("user_accounts.id")
    note: Mapped[str | None] = mapped_column(Text)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
