"""before_after_assets table model (PHASE2_DATABASE.md §12.1, P2-DB-011).

AI-generated Before/After visualizations — the GENERATED asset class
(§4.2), with its own generation lifecycle (pending/generating/
generated/failed, provider/model metadata, retry) that is materially
richer than `analysis_derived_assets`' simple compute-once lifecycle.

Structurally independent of scoring (§12.4): no column here references
`facial_analyses.overall_score`/`feature_scores`, and nothing in that
JSONB references this table — a failed or in-progress Before/After
generation can never corrupt or block the base analysis/report
(§12.3, ADR-P2-05).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.report_features import REPORT_FEATURES
from app.db.base import Base

BEFORE_AFTER_STATUSES = ("pending", "generating", "generated", "failed")

_REPORT_FEATURES_SQL = ",".join(f"'{value}'" for value in REPORT_FEATURES)
_BEFORE_AFTER_STATUSES_SQL = ",".join(f"'{value}'" for value in BEFORE_AFTER_STATUSES)


class BeforeAfterAsset(Base):
    __tablename__ = "before_after_assets"
    __table_args__ = (
        CheckConstraint(
            f"feature IN ({_REPORT_FEATURES_SQL})",
            name="ck_before_after_assets_feature_valid",
        ),
        CheckConstraint(
            f"status IN ({_BEFORE_AFTER_STATUSES_SQL})",
            name="ck_before_after_assets_status_valid",
        ),
        CheckConstraint(
            "status <> 'generated' OR generated_storage_reference IS NOT NULL",
            name="ck_before_after_assets_storage_ref_required_when_generated",
        ),
        CheckConstraint(
            "status NOT IN ('generated','failed') OR completed_at IS NOT NULL",
            name="ck_before_after_assets_completed_at_required_when_settled",
        ),
        Index("ix_before_after_assets_facial_analysis_id", "facial_analysis_id"),
        Index("ix_before_after_assets_status", "status"),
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
    # Denormalized owning-user for direct ownership checks without a join
    # through facial_analyses (DATABASE.md §10 principle, §12.1 Notes).
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    feature: Mapped[str] = mapped_column(Text, nullable=False)
    source_pose_image_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pose_images.id", ondelete="RESTRICT"),
        nullable=False,
    )
    generated_storage_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_model_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    generation_params: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# Defined outside __table_args__ so .desc() can bind to the real Column
# object — PHASE2_DATABASE.md §12.1 specifies
# (facial_analysis_id, feature, created_at DESC) for the
# latest-successful-generation-per-feature lookup (mirrors
# report_files' proven pattern, §12.1 Indexes). Note: the table has no
# `created_at` column of its own — `requested_at` is its creation
# timestamp, so the index uses that column to serve the identical
# "latest row per feature" access pattern.
Index(
    "ix_before_after_assets_facial_analysis_id_feature_requested_at",
    BeforeAfterAsset.facial_analysis_id,
    BeforeAfterAsset.feature,
    BeforeAfterAsset.requested_at.desc(),
)
