"""Initial schema for the SAI proposal export module.

Every business table carries the programme's unified columns, verbatim:
id (UUID), org_id, site_id, created_at, created_by, updated_at,
deleted_at (soft delete). Monetary amounts stay integers in 「分」.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_sai_export"
down_revision = None
branch_labels = None
depends_on = None


def _unified_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.String(length=36), nullable=False, index=True),
        sa.Column("site_id", sa.String(length=36), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "sai_quotes",
        *_unified_columns(),
        sa.Column("quote_no", sa.String(length=64), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sai_quote_calc", sa.Text(), nullable=False),
    )
    op.create_table(
        "sai_membership_benefits",
        *_unified_columns(),
        sa.Column("benefit_no", sa.String(length=64), nullable=False, unique=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
    )
    op.create_table(
        "sai_proposals",
        *_unified_columns(),
        sa.Column("proposal_no", sa.String(length=64), nullable=False, unique=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("chapters", sa.Text(), nullable=False),
        sa.Column(
            "quote_id",
            sa.Uuid(),
            sa.ForeignKey("sai_quotes.id"),
            nullable=True,
        ),
        sa.Column(
            "benefit_id",
            sa.Uuid(),
            sa.ForeignKey("sai_membership_benefits.id"),
            nullable=True,
        ),
    )
    op.create_table(
        "sai_export_logs",
        *_unified_columns(),
        sa.Column("proposal_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("proposal_no", sa.String(length=64), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("exported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sai_export_logs")
    op.drop_table("sai_proposals")
    op.drop_table("sai_membership_benefits")
    op.drop_table("sai_quotes")
