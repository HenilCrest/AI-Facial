"""Pydantic schemas for the image upload module (TASK-7.3).

Covers the upload-created response (`POST /api/v1/images/upload`, §8.4)
and the status-check response (`GET /api/v1/images/{id}`, §8.5) — matching
`API_SPEC.md`'s documented shapes, plus an additive `guideline_checks`
list so the on-screen checklist can show per-item pass/fail (PRD FR-006).
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GuidelineCheckSchema(BaseModel):
    """One photo-guideline outcome (ids match the frontend checklist)."""

    id: str
    passed: bool
    message: str | None = None


class UploadedImageCreatedSchema(BaseModel):
    """`201` response body for a newly uploaded image (§8.4)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    validation_status: str
    mime_type: str
    file_size_bytes: int
    created_at: datetime
    rejection_reason: str | None = None
    guideline_checks: list[GuidelineCheckSchema] = Field(default_factory=list)


class UploadedImageStatusSchema(BaseModel):
    """`200` response body for a validation status check (§8.5)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    validation_status: str
    rejection_reason: str | None = None
    guideline_checks: list[GuidelineCheckSchema] = Field(default_factory=list)
