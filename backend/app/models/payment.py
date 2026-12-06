"""Immutable payment, adjustment, and restriction records."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Numeric, String, Text, UniqueConstraint, text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKey, uuid_fk


class PaymentEvent(UUIDPrimaryKey, Base):
    __tablename__ = "payment_events"
    __table_args__ = (
        UniqueConstraint("invoice_id", name="uq_payment_events_invoice"),
        CheckConstraint("amount > 0", name="ck_payment_events_amount_positive"),
        ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="RESTRICT"),
    )

    invoice_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_by: Mapped[object] = uuid_fk("user_accounts.id")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class FinancialAdjustment(UUIDPrimaryKey, Base):
    __tablename__ = "financial_adjustments"
    __table_args__ = (
        CheckConstraint("kind IN ('CHARGE', 'REFUND')", name="ck_financial_adjustments_kind"),
        CheckConstraint("amount > 0", name="ck_financial_adjustments_amount_positive"),
        CheckConstraint("status IN ('PENDING', 'SETTLED')", name="ck_financial_adjustments_status"),
        ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="RESTRICT"),
        Index("ix_financial_adjustments_contract", "contract_id"),
        Index("ix_financial_adjustments_invoice", "invoice_id"),
    )

    invoice_id: Mapped[object | None] = mapped_column(UUID(as_uuid=True))
    contract_id: Mapped[object] = uuid_fk("contracts.id")
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="PENDING")
    created_by: Mapped[object] = uuid_fk("user_accounts.id")
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    settled_by: Mapped[object | None] = uuid_fk("user_accounts.id", nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class RegistrationRestriction(UUIDPrimaryKey, Base):
    __tablename__ = "registration_restrictions"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'RELEASED')", name="ck_registration_restrictions_status"),
        ForeignKeyConstraint(["source_invoice_id"], ["invoices.id"], ondelete="RESTRICT"),
        Index(
            "uq_registration_restrictions_active_source_student",
            "student_id",
            "source_invoice_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    student_id: Mapped[object] = uuid_fk("students.id")
    source_invoice_id: Mapped[object] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="ACTIVE")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[object | None] = uuid_fk("user_accounts.id", nullable=True)
