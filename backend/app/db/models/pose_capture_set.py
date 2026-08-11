"""pose_capture_sets table model (PHASE2_DATABASE.md §2.2, P2-DB-001).

The pre-analysis, resumable seven-pose capture container. Exists
independently of (and prior to) any `facial_analyses` row, mirroring
the way `uploaded_images` already exists independently of
`facial_analyses` in Phase 1 (§2.1 justification). `facial_analyses`
references a `pose_capture_sets` row only once it is frozen — this
table is never itself the content-bearing analysis record.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

POSE_CAPTURE_SET_STATUSES = ("in_progress", "frozen")


class PoseCaptureSet(Base):
    __tablename__ = "pose_capture_sets"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress','frozen')",
            name="ck_pose_capture_sets_status_valid",
        ),
        CheckConstraint(
            "status <> 'frozen' OR frozen_at IS NOT NULL",
            name="ck_pose_capture_sets_frozen_at_required_when_frozen",
        ),
        Index("ix_pose_capture_sets_user_id", "user_id"),
        Index("ix_pose_capture_sets_user_id_status", "user_id", "status"),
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
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'in_progress'"))
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    # onupdate is an ORM-level convenience (not a DB trigger) — mirrors
    # facial_analyses.updated_at (DATABASE.md §5.4); PHASE2_DATABASE.md §2.2
    # specifies the column and its now() default, bumped on any child
    # pose_images mutation, but not the update mechanism.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )


# Defined outside __table_args__ so .desc() can bind to the real Column
# object — PHASE2_DATABASE.md §2.2 specifies (user_id, created_at DESC)
# for listing a user's capture sets, mirroring facial_analyses' pattern.
Index(
    "ix_pose_capture_sets_user_id_created_at",
    PoseCaptureSet.user_id,
    PoseCaptureSet.created_at.desc(),
)
