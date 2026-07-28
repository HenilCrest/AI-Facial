"""Facial analysis repository (TASK-8.1).

The only code path that touches the `facial_analyses` table directly
(`DATABASE.md` §5.4) — the service layer never issues raw SQLAlchemy
queries against it itself. Enforces the immutability invariant from
`ARCHITECTURE.md` §5 at the data-access layer, not just by convention:
once a row reaches `status = 'completed'`, no method here will mutate
`measurements` or `analysis_content` again.
"""

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis

CURRENT_SCHEMA_VERSION = "1.0"


class AnalysisAlreadyCompletedError(Exception):
    """Raised when a caller attempts to mutate a locked (`completed`) row."""


class FacialAnalysisRepository:
    """Data access for the `facial_analyses` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_pending(
        self,
        user_id: uuid.UUID,
        questionnaire_response_id: uuid.UUID,
        uploaded_image_id: uuid.UUID,
    ) -> FacialAnalysis:
        """Persist a new `pending` analysis row (§8.6).

        Always an insert, never an update — calling the create endpoint
        again with the same input pair creates a new row rather than
        reusing one, per `API_SPEC.md` §8.6 Business Rules.
        """
        analysis = FacialAnalysis(
            user_id=user_id,
            questionnaire_response_id=questionnaire_response_id,
            uploaded_image_id=uploaded_image_id,
            schema_version=CURRENT_SCHEMA_VERSION,
            status="pending",
        )
        self._db.add(analysis)
        self._db.flush()
        return analysis

    def get_by_id(self, analysis_id: uuid.UUID) -> FacialAnalysis | None:
        """Return the analysis with `analysis_id`, or `None` if it doesn't exist.

        Ownership is not checked here — that is the service layer's
        responsibility, matching the established pattern in the
        questionnaire and upload repositories.
        """
        return self._db.get(FacialAnalysis, analysis_id)

    def mark_processing(self, analysis: FacialAnalysis) -> FacialAnalysis:
        """Transition `pending -> processing` (start of the CV stage).

        Unlike the other methods on this repository, this commits
        immediately rather than only flushing: the analysis pipeline runs
        as a long-lived background task on its own DB session (TASK-8.9),
        separate from the request that created the `pending` row, so a
        concurrent `GET /api/v1/analysis/{id}` poll (`TASK-8.11`) — using
        its own session — must be able to observe `processing` as soon as
        it starts, not only once the whole pipeline finishes.

        Raises:
            AnalysisAlreadyCompletedError: `analysis.status` is already
                `completed` — no code path may re-enter processing on a
                locked row.
        """
        self._guard_not_completed(analysis)
        analysis.status = "processing"
        self._db.commit()
        return analysis

    def mark_completed(
        self,
        analysis: FacialAnalysis,
        measurements: Mapping[str, Any],
        analysis_content: Mapping[str, Any],
        prompt_version: str,
    ) -> FacialAnalysis:
        """Transition `-> completed`, populating the pipeline's output.

        This is the only method that ever writes `measurements` or
        `analysis_content` — once called, the row is locked (`ARCHITECTURE.md`
        §5); subsequent calls to any mutating method on this row raise
        `AnalysisAlreadyCompletedError`. Commits immediately — see
        `mark_processing` for why this repository commits eagerly.
        """
        self._guard_not_completed(analysis)
        # Copied to a plain dict — `measurements` may be a `TypedDict`
        # (`FacialMeasurements`), which isn't itself assignable to the
        # model's `dict[str, Any]`-typed column, only structurally
        # equivalent to one.
        analysis.measurements = dict(measurements)
        analysis.analysis_content = dict(analysis_content)
        analysis.prompt_version = prompt_version
        analysis.status = "completed"
        self._db.commit()
        return analysis

    def mark_failed(self, analysis: FacialAnalysis) -> FacialAnalysis:
        """Transition `-> failed` (CV or LLM stage exhausted its retries).

        Never leaves `measurements`/`analysis_content` populated on a
        failed row — a failure never partially persists pipeline output.
        Commits immediately — see `mark_processing` for why this
        repository commits eagerly.
        """
        self._guard_not_completed(analysis)
        analysis.status = "failed"
        self._db.commit()
        return analysis

    def _guard_not_completed(self, analysis: FacialAnalysis) -> None:
        if analysis.status == "completed":
            raise AnalysisAlreadyCompletedError(
                f"facial_analyses row {analysis.id} is already completed and locked."
            )
