"""facial_analyses table model (DATABASE.md §5.4).

The single structured record produced by the CV + AI pipeline —
deterministic measurements plus generative analysis content
(ARCHITECTURE.md §6). This table *is* the report's content; there is
no separate content-bearing "Report" table (DATABASE.md §12).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

ANALYSIS_STATUSES = ("pending", "processing", "completed", "failed")


class FacialAnalysis(Base):
    __tablename__ = "facial_analyses"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','processing','completed','failed')",
            name="ck_facial_analyses_status_valid",
        ),
        CheckConstraint(
            "is_unlocked = false OR unlocked_at IS NOT NULL",
            name="ck_facial_analyses_unlocked_at_required_when_unlocked",
        ),
        CheckConstraint("schema_version <> ''", name="ck_facial_analyses_schema_version_not_empty"),
        Index("ix_facial_analyses_user_id", "user_id"),
        Index("ix_facial_analyses_is_unlocked", "is_unlocked"),
        Index("ix_facial_analyses_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    questionnaire_response_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questionnaire_responses.id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploaded_image_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("uploaded_images.id", ondelete="RESTRICT"),
        nullable=False,
    )
    measurements: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    analysis_content: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    is_unlocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    unlocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    # onupdate is an ORM-level convenience (not a DB trigger) — DATABASE.md
    # specifies the column and its now() default but not the update
    # mechanism, so this doesn't deviate from the documented contract.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )


# Defined outside __table_args__ so .desc() can bind to the real Column
# object — DATABASE.md §5.4/§9 specifies (user_id, created_at DESC) for
# the dashboard's most-recent-first listing query.
Index(
    "ix_facial_analyses_user_id_created_at",
    FacialAnalysis.user_id,
    FacialAnalysis.created_at.desc(),
)
