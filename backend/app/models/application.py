"""Dormitory applications."""

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey, VersionedMixin, uuid_fk


class Application(UUIDPrimaryKey, TimestampMixin, VersionedMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("desired_capacity IN (4, 6, 8)", name="ck_applications_desired_capacity"),
        CheckConstraint(
            "status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_applications_status",
        ),
        ForeignKeyConstraint(["stay_period_id"], ["stay_periods.id"], ondelete="RESTRICT"),
        Index("ix_applications_period_status", "stay_period_id", "status"),
        Index(
            "uq_applications_active_student_period",
            "student_id",
            "stay_period_id",
            unique=True,
            postgresql_where=text("status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED')"),
        ),
    )

    student_id: Mapped[object] = uuid_fk("students.id")
    stay_period_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    desired_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    submitted_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reviewed_by: Mapped[object | None] = uuid_fk("user_accounts.id", nullable=True)
    reviewed_at = mapped_column(DateTime(timezone=True))
