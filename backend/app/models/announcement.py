"""Announcements and student read markers."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKey, uuid_fk


class Announcement(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "announcements"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')", name="ck_announcements_status"),
    )

    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="DRAFT")
    author_id: Mapped[object] = uuid_fk("user_accounts.id")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnnouncementRead(Base):
    __tablename__ = "announcement_reads"
    __table_args__ = (
        ForeignKeyConstraint(["announcement_id"], ["announcements.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        Index("ix_announcement_reads_student", "student_id"),
    )

    announcement_id: Mapped[object] = mapped_column(UUID(as_uuid=True), primary_key=True)
    student_id: Mapped[object] = mapped_column(UUID(as_uuid=True), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
