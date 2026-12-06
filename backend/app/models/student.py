"""Student profiles."""

from datetime import date

from sqlalchemy import Date, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKey, VersionedMixin, soft_delete_check, uuid_fk


class Student(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, VersionedMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_students_user_id"),
        UniqueConstraint("student_code", name="uq_students_student_code"),
        UniqueConstraint("cccd", name="uq_students_cccd"),
        soft_delete_check("ck_students_soft_delete_metadata"),
    )

    user_id: Mapped[object] = uuid_fk("user_accounts.id")
    student_code: Mapped[str] = mapped_column(String(32), nullable=False)
    cccd: Mapped[str] = mapped_column(String(16), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[str] = mapped_column(String(16), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(24), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    faculty: Mapped[str] = mapped_column(String(120), nullable=False)
    class_name: Mapped[str] = mapped_column(String(80), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False)
