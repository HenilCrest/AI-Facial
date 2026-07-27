"""payments table model (DATABASE.md §5.5).

Records payment attempts (Stripe for Phase 1) against a specific
analysis and gates report unlock (ARCHITECTURE.md §4.7, §8). Multiple
rows per facial_analysis_id are expected (retries, abandoned
checkouts) — only a partial unique index restricts this to at most one
`succeeded` row per analysis.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PAYMENT_STATUSES = ("pending", "succeeded", "failed", "refunded")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("provider <> ''", name="ck_payments_provider_not_empty"),
        CheckConstraint("amount_cents > 0", name="ck_payments_amount_cents_positive"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_payments_currency_iso4217"),
        CheckConstraint(
            "status IN ('pending','succeeded','failed','refunded')",
            name="ck_payments_status_valid",
        ),
        CheckConstraint(
            "status <> 'succeeded' OR webhook_confirmed_at IS NOT NULL",
            name="ck_payments_webhook_confirmed_at_required_when_succeeded",
        ),
        Index("ix_payments_facial_analysis_id", "facial_analysis_id"),
        Index(
            "ix_payments_provider_checkout_session_id",
            "provider_checkout_session_id",
            unique=True,
        ),
        Index("ix_payments_status", "status"),
        Index(
            "ix_payments_provider_payment_intent_id_unique",
            "provider_payment_intent_id",
            unique=True,
            postgresql_where=text("provider_payment_intent_id IS NOT NULL"),
        ),
        Index(
            "ix_payments_one_succeeded_per_analysis",
            "facial_analysis_id",
            unique=True,
            postgresql_where=text("status = 'succeeded'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    facial_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("facial_analyses.id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'stripe'"))
    provider_checkout_session_id: Mapped[str] = mapped_column(Text, nullable=False)
    provider_payment_intent_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    webhook_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )
