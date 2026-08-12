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
    """One entry in `GET /api/v1/reports`'s `reports` array (§8.11).

    `capture_model`, `overall_score`, and `before_after_available` are
    Phase 2's lightweight list-summary additions (P2-DASH-001,
    `PHASE2_API_SPEC.md` §24.1) — deliberately not `from_attributes`-mapped
    since none of the three is a direct 1:1 column read (`capture_model` is
    derived, `before_after_available` is a batched cross-table lookup), so
    the router builds each item as a plain dict rather than validating
    straight off the `FacialAnalysis` ORM object.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    is_unlocked: bool
    created_at: datetime
    capture_model: str
    overall_score: float | None
    before_after_available: bool
    # From questionnaire `responses["q_name"]` when present; null for older
    # analyses submitted before that question existed.
    subject_name: str | None = None
