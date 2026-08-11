"""pose_images table model (PHASE2_DATABASE.md §2.3, P2-DB-002).

One row per required pose slot per capture set — "current row per
slot," not an append-only attempt log (§2.4): a replace updates the
existing row in place (new `storage_reference`, `status` reset,
`validation_details` cleared) rather than inserting a new attempt row.
Progress (N/7) is always derived from `COUNT(*) WHERE status='VALID'`
against this table, never stored (§2.5).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

POSE_TYPES = (
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)

CAPTURE_SOURCES = ("camera", "upload")

POSE_IMAGE_STATUSES = ("PENDING", "UPLOADED_CAPTURED", "VALIDATING", "VALID", "REJECTED")

_POSE_TYPES_SQL = ",".join(f"'{value}'" for value in POSE_TYPES)
_CAPTURE_SOURCES_SQL = ",".join(f"'{value}'" for value in CAPTURE_SOURCES)
_POSE_IMAGE_STATUSES_SQL = ",".join(f"'{value}'" for value in POSE_IMAGE_STATUSES)


class PoseImage(Base):
    __tablename__ = "pose_images"
    __table_args__ = (
        UniqueConstraint(
            "pose_capture_set_id", "pose_type", name="uq_pose_images_capture_set_pose_type"
        ),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes > 0",
            name="ck_pose_images_file_size_bytes_positive",
        ),
        CheckConstraint(
            f"pose_type IN ({_POSE_TYPES_SQL})",
            name="ck_pose_images_pose_type_valid",
        ),
        CheckConstraint(
            f"capture_source IN ({_CAPTURE_SOURCES_SQL})",
            name="ck_pose_images_capture_source_valid",
        ),
        CheckConstraint(
            f"status IN ({_POSE_IMAGE_STATUSES_SQL})",
            name="ck_pose_images_status_valid",
        ),
        CheckConstraint(
            "status <> 'VALID' OR storage_reference IS NOT NULL",
            name="ck_pose_images_storage_reference_required_when_valid",
        ),
        Index("ix_pose_images_pose_capture_set_id", "pose_capture_set_id"),
        Index("ix_pose_images_pose_capture_set_id_status", "pose_capture_set_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    pose_capture_set_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pose_capture_sets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    pose_type: Mapped[str] = mapped_column(Text, nullable=False)
    capture_source: Mapped[str] = mapped_column(Text, nullable=False)
    storage_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'PENDING'"))
    validation_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    validation_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )
