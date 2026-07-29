"""Pydantic schemas for the report module (TASK-10.5), matching the list
response shape `API_SPEC.md` §8.11 documents field-for-field. The detail
(§8.12) and download (§8.13) responses are polymorphic (locked vs.
unlocked; ready vs. pending) and are built directly as dicts in the
router instead, matching the established pattern in
`analysis/router.py` ("the three polymorphic GET response shapes... don't
share enough structure to justify one Pydantic model").
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ReportListItemSchema(BaseModel):
    """One entry in `GET /api/v1/reports`'s `reports` array (§8.11)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    is_unlocked: bool
    created_at: datetime
