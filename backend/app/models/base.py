"""Shared SQLAlchemy model mixins and types."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.extensions import db


class Base(db.Model):
    """Declarative base for all persisted entities."""

    __abstract__ = True


class UUIDPrimaryKey:
    """Generate UUID primary keys in the application process."""

    id: Mapped[object] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)


class TimestampMixin:
    """Timezone-aware creation and update timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class SoftDeleteMixin:
    """Soft-delete metadata for reusable master records."""

    is_deleted: Mapped[bool] = mapped_column(default=False, nullable=False, server_default="false")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @declared_attr
    def deleted_by(cls) -> Mapped[object | None]:
        return mapped_column(UUID(as_uuid=True), ForeignKey("user_accounts.id", ondelete="RESTRICT"))


class VersionedMixin:
    """Optimistic-lock version for snapshot-backed entities."""

    version_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")


def uuid_fk(target: str, *, nullable: bool = False):
    """Create a restrictive UUID foreign key column."""
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete="RESTRICT"), nullable=nullable
    )


def soft_delete_check(name: str) -> CheckConstraint:
    """Require deletion actor/time to agree with the soft-delete flag."""
    return CheckConstraint(
        "(is_deleted = false AND deleted_at IS NULL AND deleted_by IS NULL) "
        "OR (is_deleted = true AND deleted_at IS NOT NULL AND deleted_by IS NOT NULL)",
        name=name,
    )
