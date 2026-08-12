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
    Numeric,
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
        # Phase 2 (P2-DB-009, PHASE2_DATABASE.md §21.1): exactly one capture
        # model per row, never both, never neither — the schema-level
        # discriminator between legacy (`uploaded_image_id`) and Phase 2
        # (`pose_capture_set_id`) rows (see capture_model.py).
        CheckConstraint(
            "(uploaded_image_id IS NOT NULL AND pose_capture_set_id IS NULL) OR "
            "(uploaded_image_id IS NULL AND pose_capture_set_id IS NOT NULL)",
            name="ck_facial_analyses_exactly_one_capture_model",
        ),
        Index("ix_facial_analyses_user_id", "user_id"),
        Index("ix_facial_analyses_is_unlocked", "is_unlocked"),
        Index("ix_facial_analyses_status", "status"),
        # Phase 2 (P2-DB-007/P2-DB-009, PHASE2_DATABASE.md §16): supports a
        # future recalibration sweep ("find all analyses scored under
        # version X"). Added alongside `scoring_version` itself rather than
        # deferred to P2-DB-009, since it has no dependency on the
        # `pose_capture_set_id` column that task also introduces.
        Index("ix_facial_analyses_scoring_version", "scoring_version"),
        # Phase 2 (P2-DB-009, PHASE2_DATABASE.md §6.3/§17): at most one
        # facial_analyses row may ever reference a given capture set —
        # named explicitly (rather than relying on `unique=True` on the
        # column) so the migration that adds it via ALTER TABLE can name
        # it for a later DROP CONSTRAINT, matching the `payments`
        # unique-index convention (`ix_payments_..._unique`).
        Index(
            "ix_facial_analyses_pose_capture_set_id_unique",
            "pose_capture_set_id",
            unique=True,
        ),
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
    # Phase 2 (P2-DB-009, PHASE2_DATABASE.md §21.1): widened NOT NULL ->
    # nullable. Legacy Phase 1 rows populate this; Phase 2 (seven-pose)
    # rows leave it null and populate `pose_capture_set_id` instead — see
    # the mutual-exclusion check constraint below.
    uploaded_image_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("uploaded_images.id", ondelete="RESTRICT"),
        nullable=True,
    )
    # Phase 2 (P2-DB-009, PHASE2_DATABASE.md §6.3/§17/§21.1): populated only
    # for `capture_model = phase2` rows (see app.modules.capture.capture_model).
    # UNIQUE so at most one facial_analyses row ever references a given
    # capture set — the database-level closure of the "two Start Analysis
    # requests" race (§5.2, §17).
    pose_capture_set_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "pose_capture_sets.id",
            ondelete="RESTRICT",
            name="fk_facial_analyses_pose_capture_set_id",
        ),
        nullable=True,
    )
    measurements: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    analysis_content: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Phase 2 (P2-DB-006, PHASE2_DATABASE.md §6.3/§7/§10): versions the
    # CV/measurement-extraction methodology and the multi-view fusion
    # strategy independently of `scoring_version` (§10/§11), since each
    # can evolve on its own cadence. NULL for every Phase 1 legacy row.
    measurement_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    fusion_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Phase 2 (P2-DB-007, PHASE2_DATABASE.md §8-§10, Option C hybrid
    # decision, §9.2): scalar overall-score fields as columns, per-feature
    # detail as JSONB. `overall_score` is NUMERIC (not INTEGER) since the
    # score range/scale is not yet confirmed (register BLK-09) — this
    # column type accommodates any bounded scale without a future
    # migration. No range CHECK is added for the same reason.
    overall_score: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    overall_confidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    overall_score_contributing_features: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True
    )
    scoring_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    feature_scores: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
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
