"""Lưu các yêu cầu chuyển phòng đang chờ xử lý.

Revision ID: 0002_contract_transfers
Revises: 0001_initial_schema
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_contract_transfers"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "contract_transfers",
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_room_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_room_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("decided_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_contract_transfers_status",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_contract_transfers_reason",
        ),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["from_room_id"], ["rooms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["to_room_id"], ["rooms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["requested_by"], ["user_accounts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["decided_by"], ["user_accounts.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "ix_contract_transfers_status_created_at",
        "contract_transfers",
        ["status", "created_at"],
    )
    op.create_index(
        "uq_contract_transfers_pending_contract",
        "contract_transfers",
        ["contract_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade():
    op.drop_table("contract_transfers")
