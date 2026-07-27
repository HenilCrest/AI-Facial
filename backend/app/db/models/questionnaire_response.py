"""questionnaire_responses table model (DATABASE.md §5.2).

Persists the branching onboarding questionnaire answers, used by the
AI layer as personalization context (ARCHITECTURE.md §4.3, §6). The
question set/branching rules themselves are application configuration,
not a database entity (DATABASE.md §5.2 Notes, §12) — only answers
live here.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionnaireResponse(Base):
    __tablename__ = "questionnaire_responses"
    __table_args__ = (
        CheckConstraint(
            "jsonb_typeof(responses) = 'object' AND responses <> '{}'::jsonb",
            name="ck_questionnaire_responses_responses_non_empty_object",
        ),
        Index("ix_questionnaire_responses_user_id", "user_id"),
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
    responses: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
