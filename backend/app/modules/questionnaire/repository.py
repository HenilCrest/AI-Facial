"""Questionnaire response repository (TASK-6.4).

The only code path that touches the `questionnaire_responses` table
directly (`DATABASE.md` §5.2) — the service layer never issues raw
SQLAlchemy queries against it itself.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.questionnaire_response import QuestionnaireResponse


class QuestionnaireRepository:
    """Data access for the `questionnaire_responses` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        user_id: uuid.UUID,
        responses: dict[str, Any],
        completed_at: datetime | None,
    ) -> QuestionnaireResponse:
        """Persist a new response set.

        Always an insert, never an update — a user may submit more than one
        response set over time (`DATABASE.md` §5.2 Relationships, `API_SPEC.md`
        §8.2 Business Rules).
        """
        response = QuestionnaireResponse(
            user_id=user_id, responses=responses, completed_at=completed_at
        )
        self._db.add(response)
        self._db.flush()
        return response

    def get_by_id(self, response_id: uuid.UUID) -> QuestionnaireResponse | None:
        """Return the response set with `response_id`, or `None` if it doesn't exist.

        Ownership is not checked here — that is the service layer's
        responsibility (`API_SPEC.md` §8.3 distinguishes `403` not-owner from
        `404` not-found, which requires the caller to know whether the row
        exists at all before deciding which to raise).
        """
        return self._db.get(QuestionnaireResponse, response_id)

    def list_by_ids(self, response_ids: list[uuid.UUID]) -> list[QuestionnaireResponse]:
        """Return the response rows whose ids are in `response_ids` (any order).

        Used by the report list to resolve per-analysis subject names from
        `responses["q_name"]` without N+1 lookups.
        """
        if not response_ids:
            return []
        return (
            self._db.query(QuestionnaireResponse)
            .filter(QuestionnaireResponse.id.in_(response_ids))
            .all()
        )
