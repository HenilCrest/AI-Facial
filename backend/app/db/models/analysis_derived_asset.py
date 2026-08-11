"""analysis_derived_assets table model (PHASE2_DATABASE.md §4.3, P2-DB-010).

Feature-specific crops and annotated/geometry-overlay evidence
computed from original `pose_images`. Structurally separate from
`pose_images` (originals) and `before_after_assets` (generated) — the
DERIVED asset class in the original/derived/generated separation
(§4.2/§4.5): a generated or derived asset can never be queried, joined,
or mistaken for an original, because no column here overlaps with
either of those tables.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.report_features import REPORT_FEATURES
from app.db.base import Base

ASSET_TYPES = ("crop", "annotation")
ASSET_STATUSES = ("pending", "generated", "failed")

_REPORT_FEATURES_SQL = ",".join(f"'{value}'" for value in REPORT_FEATURES)
_ASSET_TYPES_SQL = ",".join(f"'{value}'" for value in ASSET_TYPES)
_ASSET_STATUSES_SQL = ",".join(f"'{value}'" for value in ASSET_STATUSES)


class AnalysisDerivedAsset(Base):
    __tablename__ = "analysis_derived_assets"
    __table_args__ = (
        CheckConstraint(
            f"feature IN ({_REPORT_FEATURES_SQL})",
            name="ck_analysis_derived_assets_feature_valid",
        ),
        CheckConstraint(
            f"asset_type IN ({_ASSET_TYPES_SQL})",
            name="ck_analysis_derived_assets_asset_type_valid",
        ),
        CheckConstraint(
            f"status IN ({_ASSET_STATUSES_SQL})",
            name="ck_analysis_derived_assets_status_valid",
        ),
        Index("ix_analysis_derived_assets_facial_analysis_id", "facial_analysis_id"),
        Index(
            "ix_analysis_derived_assets_facial_analysis_id_feature",
            "facial_analysis_id",
            "feature",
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
    feature: Mapped[str] = mapped_column(Text, nullable=False)
    source_pose_image_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pose_images.id", ondelete="RESTRICT"),
        nullable=False,
    )
    asset_type: Mapped[str] = mapped_column(Text, nullable=False)
    storage_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
