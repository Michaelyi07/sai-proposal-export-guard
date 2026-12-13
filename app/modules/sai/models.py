"""SQLAlchemy 2 ORM models for the SAI proposal export module.

Per the programme's unified technical conventions every business table
carries, verbatim: id (UUID), org_id, site_id, created_at, created_by,
updated_at, deleted_at (soft delete). Monetary amounts are always stored
as integers in 「分」 (cents). The corresponding Alembic migration in
alembic/versions mirrors these columns one-for-one.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


class TimestampedMixin:
    """The seven unified columns shared by all business tables."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    org_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    site_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Proposal(TimestampedMixin, Base):
    """A business proposal going through AI drafting and human review."""

    __tablename__ = "sai_proposals"

    proposal_no: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="drafting")
    # Chapter list JSON: [{chapter_no, title, kind: "ai"|"human", required,
    #   content, claims_needing_check: [{claim, verified: bool}]}]
    chapters: Mapped[dict[str, Any] | list[Any]] = mapped_column(Text, nullable=False, default="[]")
    quote_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("sai_quotes.id"), nullable=True)
    benefit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sai_membership_benefits.id"), nullable=True
    )


class Quote(TimestampedMixin, Base):
    """An approved price quote; sai_quote_calc is the amount source of truth."""

    __tablename__ = "sai_quotes"

    quote_no: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="drafting")
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # JSON: [{item, qty, unit_price_cents, amount_cents}] — integers in 「分」
    sai_quote_calc: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class MembershipBenefit(TimestampedMixin, Base):
    """A membership benefit referenced by proposals; export requires published."""

    __tablename__ = "sai_membership_benefits"

    benefit_no: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    # JSON: {summary, terms} — rendered into the proposal appendix
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ExportLog(TimestampedMixin, Base):
    """One record per successful export call (order: 导出记录写日志)."""

    __tablename__ = "sai_export_logs"

    proposal_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    proposal_no: Mapped[str] = mapped_column(String(64), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    exported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
