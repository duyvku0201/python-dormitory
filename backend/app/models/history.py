"""Append-only version snapshots and audit events."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKey


class EntityVersion(UUIDPrimaryKey, Base):
    __tablename__ = "entity_versions"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "version_no", name="uq_entity_versions_entity_version"),
        CheckConstraint(
            "entity_type IN ('STUDENT', 'ROOM', 'APPLICATION', 'CONTRACT', 'INVOICE')",
            name="ck_entity_versions_entity_type",
        ),
        CheckConstraint("version_no > 0", name="ck_entity_versions_version_positive"),
        CheckConstraint("snapshot_schema_version > 0", name="ck_entity_versions_schema_version_positive"),
        Index("ix_entity_versions_entity_id_version", "entity_type", "entity_id", "version_no"),
        ForeignKeyConstraint(["actor_id"], ["user_accounts.id"], ondelete="RESTRICT"),
    )

    entity_type: Mapped[str] = mapped_column(String(24), nullable=False)
    entity_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_schema_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    snapshot_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    actor_id: Mapped[object | None] = mapped_column(UUID(as_uuid=True))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AuditEvent(UUIDPrimaryKey, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_entity_time", "entity_type", "record_id", "occurred_at"),
        Index("ix_audit_events_actor_time", "actor_id", "occurred_at"),
        ForeignKeyConstraint(["actor_id"], ["user_accounts.id"], ondelete="RESTRICT"),
    )

    actor_id: Mapped[object | None] = mapped_column(UUID(as_uuid=True))
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    record_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    previous_version: Mapped[int | None] = mapped_column(Integer)
    new_version: Mapped[int | None] = mapped_column(Integer)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reason: Mapped[str | None] = mapped_column(Text)
    change_details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    request_id: Mapped[object | None] = mapped_column(UUID(as_uuid=True))
