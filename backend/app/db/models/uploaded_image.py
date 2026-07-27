"""uploaded_images table model (DATABASE.md §5.3).

Stores metadata and an opaque storage reference for the user's
uploaded facial photo (ARCHITECTURE.md §4.4). The binary image itself
lives in file storage, not the database — no raw bytes/EXIF here.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

VALIDATION_STATUSES = ("pending", "valid", "rejected")


class UploadedImage(Base):
    __tablename__ = "uploaded_images"
    __table_args__ = (
        CheckConstraint(
            "storage_reference <> ''", name="ck_uploaded_images_storage_reference_not_empty"
        ),
        CheckConstraint("file_size_bytes > 0", name="ck_uploaded_images_file_size_bytes_positive"),
        CheckConstraint(
            "validation_status IN ('pending','valid','rejected')",
            name="ck_uploaded_images_validation_status_valid",
        ),
        Index("ix_uploaded_images_user_id", "user_id"),
        Index("ix_uploaded_images_validation_status", "validation_status"),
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
    storage_reference: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'pending'")
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
