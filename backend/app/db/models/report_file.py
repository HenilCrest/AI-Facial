"""report_files table model (DATABASE.md §5.6).

Represents a generated, downloadable PDF artifact rendered from a
facial_analyses row (ARCHITECTURE.md §4.8). Kept separate from
facial_analyses because PDF generation is independently retryable and
template-versioned, with its own failure mode.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

REPORT_FILE_STATUSES = ("pending", "generated", "failed")


class ReportFile(Base):
    __tablename__ = "report_files"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','generated','failed')",
            name="ck_report_files_status_valid",
        ),
        CheckConstraint(
            "status <> 'generated' OR storage_reference IS NOT NULL",
            name="ck_report_files_storage_reference_required_when_generated",
        ),
        CheckConstraint(
            "template_version <> ''", name="ck_report_files_template_version_not_empty"
        ),
        Index("ix_report_files_facial_analysis_id", "facial_analysis_id"),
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
    storage_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_version: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


# Defined outside __table_args__ so .desc() can bind to the real Column
# object — DATABASE.md §5.6/§9 specifies (facial_analysis_id, created_at
# DESC) for fetching the most recently generated file for an analysis.
Index(
    "ix_report_files_facial_analysis_id_created_at",
    ReportFile.facial_analysis_id,
    ReportFile.created_at.desc(),
)
