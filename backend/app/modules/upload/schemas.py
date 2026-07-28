"""Pydantic schemas for the image upload module (TASK-7.3).

Covers the upload-created response (`POST /api/v1/images/upload`, §8.4)
and the status-check response (`GET /api/v1/images/{id}`, §8.5) — matching
`API_SPEC.md`'s documented shapes field-for-field.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UploadedImageCreatedSchema(BaseModel):
    """`201` response body for a newly uploaded image (§8.4)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    validation_status: str
    mime_type: str
    file_size_bytes: int
    created_at: datetime


class UploadedImageStatusSchema(BaseModel):
    """`200` response body for a validation status check (§8.5)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    validation_status: str
    rejection_reason: str | None = None
