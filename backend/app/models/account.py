"""User accounts and roles."""

from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKey, soft_delete_check


class UserAccount(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "user_accounts"
    __table_args__ = (
        CheckConstraint("role IN ('ADMIN', 'MANAGER', 'STUDENT')", name="ck_user_accounts_role"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE', 'LOCKED')", name="ck_user_accounts_status"),
        soft_delete_check("ck_user_accounts_soft_delete_metadata"),
    )

    email_normalized: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, default="STUDENT")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
