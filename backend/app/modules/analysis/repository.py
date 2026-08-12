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


class AnalysisAlreadyScoredError(Exception):
    """Raised when a caller attempts to re-run scoring on an already-scored row.

    P2-SCORE-008: no scheduled job, trigger, or endpoint may silently
    recalculate/overwrite a previously-written `scoring_version`/
    `overall_score`/`feature_scores` — a user wanting a newer methodology
    must start a new analysis, not have this one's fields mutated
    (`PHASE2_DATABASE.md` §11, `PHASE2_SCORING_SPEC.md` §23-§24).
    """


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

    def get_by_pose_capture_set_id(self, pose_capture_set_id: uuid.UUID) -> FacialAnalysis | None:
        """Return the analysis frozen from `pose_capture_set_id`, or `None` (P2-API-007).

        At most one row can ever match — `ix_facial_analyses_pose_capture_set_id_unique`
        (P2-DB-009) — backing the Phase 2 Start Analysis idempotent-replay
        path (`PHASE2_API_SPEC.md` §12.2).
        """
        return (
            self._db.query(FacialAnalysis)
            .filter(FacialAnalysis.pose_capture_set_id == pose_capture_set_id)
            .one_or_none()
        )

    def list_by_user(
        self, user_id: uuid.UUID, page: int, page_size: int
    ) -> tuple[list[FacialAnalysis], int]:
        """Return a page of `user_id`'s analyses, most-recent-first, plus the total count.

        Backs `GET /api/v1/reports` (`API_SPEC.md` §8.11, TASK-10.5) via the
        `(user_id, created_at DESC)` composite index already defined on this
        model — both locked and unlocked analyses are included; the payment
        gate is enforced only by the detail/download endpoints, not this list.
        """
        base_query = self._db.query(FacialAnalysis).filter(FacialAnalysis.user_id == user_id)
        total = base_query.count()
        items = (
            base_query.order_by(FacialAnalysis.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def count_unlocked_by_user(self, user_id: uuid.UUID) -> int:
        """Return how many of `user_id`'s analyses are unlocked (dashboard stats)."""
        return (
            self._db.query(FacialAnalysis)
            .filter(FacialAnalysis.user_id == user_id, FacialAnalysis.is_unlocked.is_(True))
            .count()
        )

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

    def save_phase2_cv_results(
        self,
        analysis: FacialAnalysis,
        *,
        measurements: Mapping[str, Any],
        measurement_version: str,
        fusion_version: str,
    ) -> FacialAnalysis:
        """Persist Phase 5's CV-stage output (P2-CV-006/008).

        Deliberately does **not** transition `status` to `completed` — that
        would falsely claim the whole pipeline finished when Phase 6
        (scoring) and the LLM narrative stage haven't run yet (neither is
        built; `PHASE2_TASKS.md` Phase 5 is CV only). The row stays
        `processing`, exactly where `run_pipeline` already left it before
        calling this method; a future scoring-stage orchestrator resumes
        from these populated fields (`measurements`/`measurement_version`/
        `fusion_version` non-null, `feature_scores` still null, is how it
        would recognize "CV done, scoring not yet run").

        Raises:
            AnalysisAlreadyCompletedError: `analysis.status` is already
                `completed` — mirrors every other mutating method here.
        """
        self._guard_not_completed(analysis)
        analysis.measurements = dict(measurements)
        analysis.measurement_version = measurement_version
        analysis.fusion_version = fusion_version
        self._db.commit()
        return analysis

    def save_phase2_scoring_results(
        self,
        analysis: FacialAnalysis,
        *,
        feature_scores: Mapping[str, Any],
        overall_score: float | None,
        overall_confidence: str | None,
        overall_score_contributing_features: list[str],
        scoring_version: str,
    ) -> FacialAnalysis:
        """Persist Phase 6's scoring-stage output (P2-SCORE-007).

        Writes only the scoring columns/JSONB — `analysis_content` (the
        LLM's write path) is never touched here, matching this task's
        "structurally distinct write path" acceptance criterion; the only
        methods that ever write `analysis_content` are `mark_completed`
        and `replace_analysis_content`, neither called by nor calling
        this method.

        Deliberately does not itself transition `status` — writing the
        scoring columns is kept a narrow, single-purpose write (this
        task's "structurally distinct write path" acceptance criterion).
        The caller (`AnalysisService._run_phase2_scoring_stage`)
        transitions status separately via `mark_phase2_processing_complete`
        once this call succeeds.

        Raises:
            AnalysisAlreadyCompletedError: `analysis.status` is already
                `completed`.
            AnalysisAlreadyScoredError: `analysis.scoring_version` is
                already set — this row has already been scored once
                (P2-SCORE-008: no silent recalculation).
        """
        self._guard_not_completed(analysis)
        if analysis.scoring_version is not None:
            raise AnalysisAlreadyScoredError(
                f"facial_analyses row {analysis.id} was already scored "
                f"(scoring_version={analysis.scoring_version!r}); scoring fields "
                "are never recalculated in place."
            )
        analysis.feature_scores = dict(feature_scores)
        analysis.overall_score = overall_score
        analysis.overall_confidence = overall_confidence
        analysis.overall_score_contributing_features = list(overall_score_contributing_features)
        analysis.scoring_version = scoring_version
        self._db.commit()
        return analysis

    def mark_phase2_processing_complete(self, analysis: FacialAnalysis) -> FacialAnalysis:
        """Transition a Phase 2 row `processing -> completed` once CV+scoring are done.

        Unlike `mark_completed` (the legacy/Phase 1 transition), this never
        writes `analysis_content`/`prompt_version` — the LLM narrative
        stage for Phase 2 (Phase 7+) isn't wired into this pipeline yet, so
        a Phase 2 row reaches `completed` with `analysis_content` still
        `None` (both columns are nullable; no CHECK constraint ties them to
        `status`). This is exactly the "CV + scoring done" signal
        `_run_phase2_cv_stage`'s docstring already anticipated a future
        orchestrator stage would look for — `PHASE2_ARCHITECTURE.md` §17/
        `PHASE2_DATABASE.md` §19 reuse the existing enum unmodified, so no
        new status value is introduced here.

        Raises:
            AnalysisAlreadyCompletedError: `analysis.status` is already
                `completed`.
        """
        self._guard_not_completed(analysis)
        analysis.status = "completed"
        self._db.commit()
        return analysis

    def replace_analysis_content(
        self, analysis: FacialAnalysis, analysis_content: Mapping[str, Any]
    ) -> FacialAnalysis:
        """Replace `analysis_content` on an already-`completed` analysis.

        Client-directed exception to the usual "completed analyses are
        locked" rule: report enrichment expands the Phase 8 terse
        summaries into the richer field set the on-screen report and PDF
        both render (`observations` / `strengths` / `recommendations`).
        Persisting that expansion here means the on-screen report matches
        the detailed PDF, instead of enrichment remaining PDF-only and
        transient. Flushes only — the caller's session owns the commit
        (matches `report/repository.py`).
        """
        analysis.analysis_content = dict(analysis_content)
        self._db.flush()
        return analysis

    def mark_failed(self, analysis: FacialAnalysis) -> FacialAnalysis:
        """Transition `-> failed` (a stage exhausted its retries, or hit an
        unexpected exception — CV, LLM, or, per P2-ERR-003, Phase 2 scoring).

        Only ever sets `status`; it never itself writes `measurements` or
        `analysis_content`, so it cannot introduce partial pipeline output
        on a row that didn't already have some. It also does **not**
        retroactively clear output an earlier stage already committed —
        for the legacy CV/LLM path neither field is ever set before this
        is called, so a failed legacy row has neither populated; for a
        Phase 2 row that reached scoring, `save_phase2_cv_results` may
        already have committed `measurements`/`measurement_version`/
        `fusion_version` before the scoring stage failed, and those stay
        in place as reusable evidence rather than being discarded.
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
