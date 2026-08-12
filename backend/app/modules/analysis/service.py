"""Analysis pipeline orchestration service (TASK-8.9).

The top-level function composing the CV stage (`cv/pipeline.py`), prompt
construction (`ai/prompt_builder.py`), and the LLM stage with validation
and retry (`ai/llm_client.py`, `ai/response_validator.py`, `ai/retry.py`)
into persistence (`repository.py`) — matching the sequence in
`ARCHITECTURE.md` §7. The CV and LLM stages are handled in separate
`try`/`except` blocks against separate exception families, per `CLAUDE.md`
§6's requirement that the deterministic and generative stages never share
one function's error handling.

Runs off the request path (`API_SPEC.md` §8.6: `POST /api/v1/analysis`
returns `202` immediately) — see `router.py` for how this is scheduled as
a `BackgroundTasks` callback on its own DB session, independent of the
request's.
"""

import logging
import time
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.observability import record_stage_failure, stage_timer
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_image import POSE_TYPES, PoseImage
from app.modules.analysis.ai.llm_factory import LLMGenerator
from app.modules.analysis.ai.prompt_builder import build_prompt
from app.modules.analysis.ai.response_validator import validate_response
from app.modules.analysis.ai.retry import (
    DEFAULT_BACKOFF_SECONDS,
    LLMStageExhaustedError,
    call_with_retry,
)
from app.modules.analysis.configurable_scoring import (
    ConfigurableOverallAggregation,
    ConfigurableScoringFormula,
)
from app.modules.analysis.cv.opencv_service import FacialMeasurements
from app.modules.analysis.cv.pipeline import CVError, ModelNotAvailableError, run_cv_pipeline
from app.modules.analysis.derived_asset_generation import generate_and_persist_derived_assets
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.derived_asset_storage import DerivedAssetStorage
from app.modules.analysis.feature_confidence import HeuristicConfidenceStrategy
from app.modules.analysis.normalization import SymmetryOnlyNormalization
from app.modules.analysis.overall_confidence import AverageOverallConfidence
from app.modules.analysis.phase2_pipeline import run_phase2_cv_pipeline
from app.modules.analysis.phase2_scoring_pipeline import run_phase2_scoring_pipeline
from app.modules.analysis.repository import (
    CURRENT_SCHEMA_VERSION,
    AnalysisAlreadyScoredError,
    FacialAnalysisRepository,
)
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository

logger = logging.getLogger(__name__)


class AnalysisService:
    """Orchestrates the full CV + AI pipeline for one `facial_analyses` row."""

    def __init__(
        self,
        analysis_repository: FacialAnalysisRepository,
        questionnaire_repository: QuestionnaireRepository,
        image_repository: UploadedImageRepository,
        storage: StorageBackend,
        llm_client: LLMGenerator,
        retry_backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
        retry_sleep: Callable[[float], None] = time.sleep,
        db: Session | None = None,
        capture_set_repository: PoseCaptureSetRepository | None = None,
        pose_image_repository: PoseImageRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._analysis_repository = analysis_repository
        self._questionnaire_repository = questionnaire_repository
        self._image_repository = image_repository
        self._storage = storage
        self._llm_client = llm_client
        self._retry_backoff_seconds = retry_backoff_seconds
        self._retry_sleep = retry_sleep
        # Phase 2 (P2-API-007) — only required by `create_phase2_analysis`,
        # optional here so every existing legacy-path construction site
        # (single-photo pipeline runs, tests) is unaffected.
        self._db = db
        self._capture_set_repository = capture_set_repository
        self._pose_image_repository = pose_image_repository
        # Phase 5 (P2-CV-003/005/007) — only required by the Phase 2 CV
        # stage (`_run_phase2_cv_stage`); lazily resolved via
        # `get_settings()` if not supplied, so every existing construction
        # site (legacy-only tests, the pre-Phase-5 Phase 2 tests) is
        # unaffected. Explicit DI is preferred where the caller has it
        # (`router.py`).
        self._settings = settings

    def create_analysis(
        self,
        user_id: uuid.UUID,
        questionnaire_response_id: uuid.UUID,
        uploaded_image_id: uuid.UUID,
    ) -> FacialAnalysis:
        """Validate inputs and create a new `pending` analysis row (§8.6).

        Raises:
            NotFoundError: Either referenced id doesn't exist or isn't
                owned by `user_id` — merged into one status code per
                `API_SPEC.md` §8.6 (deliberately not distinguishing
                "missing" from "not yours" for these input references).
            ConflictError: The questionnaire hasn't been completed, or the
                image hasn't passed validation (`validation_status !=
                'valid'`).
        """
        questionnaire_response = self._questionnaire_repository.get_by_id(questionnaire_response_id)
        if questionnaire_response is None or questionnaire_response.user_id != user_id:
            raise NotFoundError("No questionnaire response was found with that id.")
        if questionnaire_response.completed_at is None:
            raise ConflictError("The questionnaire has not been completed yet.")

        image = self._image_repository.get_by_id(uploaded_image_id)
        if image is None or image.user_id != user_id:
            raise NotFoundError("No uploaded image was found with that id.")
        if image.validation_status != "valid":
            raise ConflictError("The uploaded image has not passed validation yet.")

        return self._analysis_repository.create_pending(
            user_id, questionnaire_response_id, uploaded_image_id
        )

    def create_phase2_analysis(
        self,
        user_id: uuid.UUID,
        questionnaire_response_id: uuid.UUID,
        pose_capture_set_id: uuid.UUID,
    ) -> tuple[FacialAnalysis, bool]:
        """Validate readiness and freeze `pose_capture_set_id` into a new analysis.

        `PHASE2_API_SPEC.md` §12.2's extended `POST /api/v1/analysis` path —
        the Phase 2 counterpart to `create_analysis` above, kept as a
        separate method (rather than branching inside `create_analysis`)
        so the unchanged legacy path's signature/return type never has to
        accommodate the Phase 2 idempotent-replay case.

        Returns:
            `(analysis, created)` — `created` is `False` only on the
            idempotent-replay path (a second call for an already-frozen
            set returns the existing analysis, so the router can respond
            `200 OK` rather than `202`, per §12.2).

        Raises:
            NotFoundError: the capture set doesn't exist or isn't owned
                by `user_id`, or the questionnaire response doesn't
                exist/isn't owned.
            ConflictError: the questionnaire hasn't been completed, or
                the capture set isn't `in_progress` with all seven poses
                `VALID` and no existing analysis already stands in for it
                (`409 CAPTURE_NOT_READY`).
        """
        if (
            self._db is None
            or self._capture_set_repository is None
            or self._pose_image_repository is None
        ):
            raise RuntimeError(
                "AnalysisService was constructed without Phase 2 dependencies "
                "(db/capture_set_repository/pose_image_repository)."
            )

        questionnaire_response = self._questionnaire_repository.get_by_id(questionnaire_response_id)
        if questionnaire_response is None or questionnaire_response.user_id != user_id:
            raise NotFoundError("No questionnaire response was found with that id.")
        if questionnaire_response.completed_at is None:
            raise ConflictError("The questionnaire has not been completed yet.")

        capture_set = self._capture_set_repository.get_by_id(pose_capture_set_id)
        if capture_set is None or capture_set.user_id != user_id:
            raise NotFoundError("No capture set was found with that id.")

        not_ready_error = ConflictError(
            "This capture set is not ready to start analysis — all seven poses "
            "must be validated first.",
            errors=[{"field": "pose_capture_set_id", "code": "CAPTURE_NOT_READY"}],
        )

        if capture_set.status != "in_progress":
            existing = self._analysis_repository.get_by_pose_capture_set_id(pose_capture_set_id)
            if existing is not None:
                return existing, False
            raise not_ready_error

        pose_images = self._pose_image_repository.list_by_capture_set(pose_capture_set_id)
        valid_count = sum(1 for image in pose_images if image.status == "VALID")
        if valid_count != len(POSE_TYPES):
            raise not_ready_error

        analysis = freeze_capture_set_and_create_analysis(
            self._db,
            pose_capture_set_id=pose_capture_set_id,
            user_id=user_id,
            questionnaire_response_id=questionnaire_response_id,
            schema_version=CURRENT_SCHEMA_VERSION,
        )
        if analysis is None:
            # Lost the freeze race to a concurrent request (§31 #4) — the
            # database's UNIQUE (pose_capture_set_id) constraint means a
            # winner already exists; return it rather than erroring.
            existing = self._analysis_repository.get_by_pose_capture_set_id(pose_capture_set_id)
            if existing is None:
                raise not_ready_error
            return existing, False

        return analysis, True

    def get_status(self, user_id: uuid.UUID, analysis_id: uuid.UUID) -> FacialAnalysis:
        """Fetch an analysis the caller owns, for status polling (§8.7).

        Raises `NotFoundError` (`404`) when the row doesn't exist at all,
        and `ForbiddenError` (`403`) when it exists but belongs to someone
        else — `API_SPEC.md` §8.7 documents both as distinct status codes.
        """
        analysis = self._analysis_repository.get_by_id(analysis_id)
        if analysis is None:
            raise NotFoundError("No analysis was found with that id.")
        if analysis.user_id != user_id:
            raise ForbiddenError("You do not have access to this analysis.")
        return analysis

    def run_pipeline(self, analysis_id: uuid.UUID) -> None:
        """Run the full pipeline for `analysis_id`, updating its status as it goes.

        Transitions `pending -> processing -> completed` on success, or
        `-> failed` on either stage's failure. Deliberately does not
        re-raise CV/LLM domain failures — those are expected, terminal
        outcomes recorded on the row itself, not exceptional conditions
        for a caller to handle (there is no request left to respond to by
        the time this runs; see `router.py`).

        A `None` analysis (row not found) is defensive-only — the caller
        just created this id moments before scheduling this task.
        """
        analysis = self._analysis_repository.get_by_id(analysis_id)
        if analysis is None:
            logger.error("Analysis pipeline invoked for missing id: %s", analysis_id)
            return

        # Pipeline is deferred until after Stripe payment succeeds. Webhook
        # retries must not re-enter CV/LLM once work has already started or
        # finished (`pending` is the only eligible starting state).
        if analysis.status != "pending":
            logger.info(
                "Analysis %s: skipping pipeline (status=%s).",
                analysis_id,
                analysis.status,
            )
            return

        if analysis.uploaded_image_id is None:
            # A Phase 2 (seven-pose, `pose_capture_set_id`-based) row —
            # Phase 5's multi-pose CV pipeline (`PHASE2_TASKS.md` §11,
            # P2-CV-001..008), distinct from the legacy single-photo path
            # below. Chains CV -> scoring -> `completed` (see
            # `_run_phase2_cv_stage`'s docstring) — the LLM narrative stage
            # (Phase 7+) still isn't wired in, so `analysis_content` stays
            # `None` even once `completed`.
            self._analysis_repository.mark_processing(analysis)
            logger.info("Analysis %s: Phase 2 CV stage starting.", analysis_id)
            self._run_phase2_cv_stage(analysis)
            return

        self._analysis_repository.mark_processing(analysis)
        logger.info("Analysis %s: CV stage starting.", analysis_id)

        try:
            measurements = self._run_cv_stage(analysis.uploaded_image_id)
        except ModelNotAvailableError:
            # An ops/deployment misconfiguration (missing model asset), not
            # a per-request failure — logged at `error` rather than
            # `warning` so it doesn't blend in with ordinary CV failures,
            # even though the analysis row's outcome is the same either way.
            logger.error(
                "Analysis %s: CV stage failed — model asset unavailable (deployment issue).",
                analysis_id,
                exc_info=True,
            )
            self._analysis_repository.mark_failed(analysis)
            return
        except (CVError, StorageError, RuntimeError):
            # `StorageError`/`RuntimeError` cover the CV stage's own
            # defensive lookups (missing image row, unreadable storage
            # object) — without this, either would escape untyped and
            # leave the analysis stuck at `processing` forever instead of
            # transitioning to `failed` (`ARCHITECTURE.md` §10: no
            # ambiguous pipeline state).
            logger.warning("Analysis %s: CV stage failed.", analysis_id, exc_info=True)
            self._analysis_repository.mark_failed(analysis)
            return

        logger.info(
            "Analysis %s: CV stage complete; LLM stage starting (client=%s).",
            analysis_id,
            type(self._llm_client).__name__,
        )

        try:
            questionnaire_responses = self._get_questionnaire_responses(
                analysis.questionnaire_response_id
            )
            prompt = build_prompt(measurements, questionnaire_responses)

            def attempt() -> dict[str, Any]:
                raw_text = self._llm_client.generate(prompt.text)
                return validate_response(raw_text)

            analysis_content = call_with_retry(
                attempt, backoff_seconds=self._retry_backoff_seconds, sleep=self._retry_sleep
            )
        except LLMStageExhaustedError:
            logger.warning(
                "Analysis %s: LLM stage exhausted its retry.", analysis_id, exc_info=True
            )
            self._analysis_repository.mark_failed(analysis)
            return
        except Exception:  # noqa: BLE001 - last-resort stage boundary; see docstring
            # Same rationale as the CV stage's broadened catch above: a
            # `RuntimeError` from `_get_questionnaire_responses`'s defensive
            # lookup, or any other unexpected failure while building the
            # prompt or calling the LLM, must still transition the analysis
            # to `failed` rather than escape to the generic background-task
            # handler with no status update.
            logger.error("Analysis %s: LLM stage failed unexpectedly.", analysis_id, exc_info=True)
            self._analysis_repository.mark_failed(analysis)
            return

        self._analysis_repository.mark_completed(
            analysis,
            measurements=measurements,
            analysis_content=analysis_content,
            prompt_version=prompt.version,
        )
        logger.info("Analysis %s: completed.", analysis_id)

    def _run_cv_stage(self, uploaded_image_id: uuid.UUID) -> FacialMeasurements:
        image = self._image_repository.get_by_id(uploaded_image_id)
        if image is None:
            # `uploaded_images` is a `RESTRICT`-on-delete FK target (DATABASE.md
            # §5.4), so this row cannot have been deleted out from under an
            # existing analysis — a `None` here means the referenced id was
            # invalid, which TASK-8.10's endpoint validation should already
            # have rejected before this row was ever created.
            raise RuntimeError(f"Referenced uploaded_image {uploaded_image_id} no longer exists.")
        if image.storage_reference is None:
            # `storage_reference` is only nullable for a rejected upload
            # (`ck_uploaded_images_storage_reference_required_unless_rejected`,
            # DATABASE.md); reaching the CV stage means it was accepted.
            raise RuntimeError(f"Uploaded image {uploaded_image_id} has no storage reference.")
        image_bytes = self._storage.read(image.storage_reference)
        return run_cv_pipeline(image_bytes)

    def _run_phase2_cv_stage(self, analysis: FacialAnalysis) -> None:
        """Phase 5 (P2-CV-001..008): load, extract, route, fuse, assemble, persist.

        Chains into the Phase 6 scoring stage (`_run_phase2_scoring_stage`)
        once CV output is saved, which itself transitions the row to
        `completed` via `mark_phase2_processing_complete` once scoring
        succeeds — with `measurements`/`measurement_version`/
        `fusion_version`/`feature_scores`/`overall_score` all populated,
        but `analysis_content`/`prompt_version` still `None`: the LLM
        narrative (Phase 7+) still doesn't exist. `ARCHITECTURE.md` §17's
        `ANALYZING`/`REPORT_GENERATING`/`READY_LOCKED` states map onto the
        existing `processing`/`completed` + `is_unlocked` model — no new
        top-level status is introduced here.
        """
        if self._pose_image_repository is None:
            logger.error(
                "Analysis %s: Phase 2 CV stage requires pose_image_repository, "
                "AnalysisService was constructed without it.",
                analysis.id,
            )
            self._analysis_repository.mark_failed(analysis)
            return

        pose_images = self._pose_image_repository.list_by_capture_set(analysis.pose_capture_set_id)

        # P2-CV-001: load every validated pose original from storage.
        # Failure to load any one asset is a distinct, logged error — kept
        # in the same bucket as a P2-CV-002 extraction failure below
        # (both mean "this pose's evidence is unavailable") so both are
        # governed by the one BLK-22 policy setting rather than two
        # separately-invented failure paths.
        pose_bytes: dict[str, bytes] = {}
        validation_details_by_pose: dict[str, dict[str, Any] | None] = {}
        load_errors: dict[str, str] = {}
        for pose_image in pose_images:
            validation_details_by_pose[pose_image.pose_type] = pose_image.validation_details
            if pose_image.storage_reference is None:
                load_errors[pose_image.pose_type] = "no storage_reference on a VALID pose image"
                logger.error(
                    "Analysis %s: pose %s has no storage_reference (P2-CV-001 load failure).",
                    analysis.id,
                    pose_image.pose_type,
                )
                # P2-OBS-005: same counter as a P2-CV-002 extraction failure
                # below — this docstring's own "one bucket, one BLK-22
                # policy" rationale applies equally to operational counts.
                record_stage_failure("phase2_cv_per_pose")
                continue
            try:
                pose_bytes[pose_image.pose_type] = self._storage.read(pose_image.storage_reference)
            except StorageError as exc:
                load_errors[pose_image.pose_type] = str(exc)
                logger.error(
                    "Analysis %s: failed to load pose %s from storage (P2-CV-001).",
                    analysis.id,
                    pose_image.pose_type,
                    exc_info=True,
                )
                record_stage_failure("phase2_cv_per_pose")

        settings = self._settings or get_settings()

        # P2-OBS-003: per-stage duration for the CV+fusion stage (this
        # pipeline call covers both — `phase2_pipeline.py` runs extraction
        # and fusion in one pass, matching `PHASE2_ARCHITECTURE.md` §27's
        # data-flow diagram C, which has no separately-observable boundary
        # between the two).
        with stage_timer(
            logger,
            "phase2_cv_fusion",
            analysis_id=analysis.id,
            user_id=analysis.user_id,
            pose_count=len(pose_bytes),
        ):
            result = run_phase2_cv_pipeline(
                pose_bytes,
                pose_validation_details=validation_details_by_pose,
                disagreement_relative_threshold=settings.cv_fusion_disagreement_relative_threshold,
            )

        all_errors = {**load_errors, **result.per_pose_errors}
        if all_errors:
            logger.warning(
                "Analysis %s: %d of %d pose(s) unavailable for CV (load+extraction): %s",
                analysis.id,
                len(all_errors),
                len(POSE_TYPES),
                sorted(all_errors),
            )
            # BLK-22 (`P2-CV-007`): not yet confirmed whether a single-pose
            # CV exception should degrade gracefully or fail the whole
            # analysis. `graceful_degrade` (the default) is the
            # architecture doc's own 🔵 proposed-not-confirmed direction;
            # this stays swappable to `fail_analysis` via config without a
            # code change once BLK-22 is decided.
            if settings.cv_single_pose_exception_policy == "fail_analysis":
                record_stage_failure("phase2_cv_fusion")
                self._analysis_repository.mark_failed(analysis)
                return

        self._analysis_repository.save_phase2_cv_results(
            analysis,
            measurements=result.measurements,
            measurement_version=result.measurement_version,
            fusion_version=result.fusion_version,
        )
        logger.info(
            "Analysis %s: Phase 2 CV stage complete (measurement_version=%s, fusion_version=%s).",
            analysis.id,
            result.measurement_version,
            result.fusion_version,
        )

        self._generate_derived_evidence(analysis, pose_images, pose_bytes)
        self._run_phase2_scoring_stage(analysis, settings)

    def _generate_derived_evidence(
        self, analysis: FacialAnalysis, pose_images: list[PoseImage], pose_bytes: dict[str, bytes]
    ) -> None:
        """Phase 9 (P2-DERIV-001..004): best-effort per-feature crop/annotation
        generation, reusing the pose bytes already loaded for the CV stage.

        A P1 enhancement (`PHASE2_TASKS.md` §15) — never allowed to affect
        `facial_analyses.status` or block the scoring stage that follows it,
        so any unexpected failure here is caught and logged rather than
        propagated. `generate_and_persist_derived_assets` itself already
        handles every per-feature failure gracefully; this catch is only for
        a failure outside any single feature's scope (e.g. a DB error).
        """
        if self._db is None:
            logger.warning(
                "Analysis %s: skipping derived evidence generation — no DB session available.",
                analysis.id,
            )
            return
        try:
            generate_and_persist_derived_assets(
                analysis,
                pose_images,
                pose_bytes,
                storage=DerivedAssetStorage(self._storage),
                repository=AnalysisDerivedAssetRepository(self._db),
            )
        except Exception:  # noqa: BLE001 - stage boundary; see docstring
            logger.error(
                "Analysis %s: derived evidence generation failed unexpectedly.",
                analysis.id,
                exc_info=True,
            )

    def _run_phase2_scoring_stage(self, analysis: FacialAnalysis, settings: Settings) -> None:
        """Phase 6 (P2-SCORE-001..009): normalize, score, aggregate, persist.

        Runs immediately after the CV stage saves `measurements` onto
        `analysis` (same in-memory row, already committed).

        Strategy injection: `configurable_scoring.ConfigurableScoringFormula`/
        `ConfigurableOverallAggregation` (explicit product direction,
        2026-08-10 — see that module's docstring) read `scoring_config.py`'s
        declarative per-feature metric definitions, every one a
        self-referential left/right (or equivalent paired-view) comparison
        needing no invented reference/ideal proportion — unlike a raw
        proportion-ratio signal scored in isolation, which would require
        inventing an implicit "ideal face" model, i.e. exactly the excluded
        golden-ratio/beauty-score framing (`PHASE2_REQUIREMENTS_ANALYSIS.md`
        §11). A feature with no configured metric (or too few computable
        ones) still resolves honestly to `insufficient_evidence` with
        `score: null`, never a fabricated number — the pipeline's existing
        `ScoringFormulaUnavailableError` downgrade path
        (`phase2_scoring_pipeline.py`) is unchanged.

        Never raises past this method. A per-feature scoring shortfall
        (no formula configured, insufficient evidence) is not an
        exception at all — `run_phase2_scoring_pipeline` already resolves
        those to `insufficient_evidence`/`score: null` internally
        (`ARCHITECTURE.md` §21's "Scoring failure" row) and this method
        completes normally. Only a genuinely unexpected exception (a bug,
        not a per-feature data gap) reaches the `except` below; per
        P2-ERR-003/`ARCHITECTURE.md` §10 ("no ambiguous pipeline state"),
        that transitions the row to `failed` — mirroring the legacy
        CV/LLM stages' existing failure handling — rather than leaving it
        stuck at `processing` forever with no externally-visible signal
        that anything went wrong. The CV output `save_phase2_cv_results`
        already committed (`measurements`/`measurement_version`/
        `fusion_version`) is **not** cleared by `mark_failed` — it remains
        on the row as evidence a future analysis attempt could reuse
        without re-running CV, satisfying P2-ERR-003's "does not require
        re-running CV extraction" criterion via data preservation rather
        than a live retry endpoint (none is specified for this stage in
        `PHASE2_API_SPEC.md` — only Before/After has one, §20.3).
        `AnalysisAlreadyScoredError` specifically guards against ever
        double-writing (P2-SCORE-008).
        """
        try:
            # P2-OBS-003: per-stage duration for scoring.
            with stage_timer(
                logger, "phase2_scoring", analysis_id=analysis.id, user_id=analysis.user_id
            ):
                result = run_phase2_scoring_pipeline(
                    analysis.measurements or {},
                    structurally_non_scorable_features=frozenset(
                        settings.scoring_structurally_non_scorable_features
                    ),
                    normalization_strategy=SymmetryOnlyNormalization(),
                    scoring_formula=ConfigurableScoringFormula(),
                    confidence_strategy=HeuristicConfidenceStrategy(),
                    overall_aggregation_strategy=ConfigurableOverallAggregation(),
                    overall_confidence_strategy=AverageOverallConfidence(),
                )
        except Exception:  # noqa: BLE001 - stage boundary; see docstring
            logger.error(
                "Analysis %s: Phase 2 scoring stage failed unexpectedly.",
                analysis.id,
                exc_info=True,
            )
            # P2-OBS-005: scoring-stage failure counter — the "Scoring
            # failure" row in `PHASE2_ARCHITECTURE.md` §21.
            record_stage_failure("phase2_scoring")
            self._analysis_repository.mark_failed(analysis)
            return

        try:
            self._analysis_repository.save_phase2_scoring_results(
                analysis,
                feature_scores=result.feature_scores,
                overall_score=result.overall_score,
                overall_confidence=result.overall_confidence,
                overall_score_contributing_features=result.overall_score_contributing_features,
                scoring_version=result.scoring_version,
            )
        except AnalysisAlreadyScoredError:
            logger.warning(
                "Analysis %s: scoring stage re-entered a row already scored; skipping write.",
                analysis.id,
            )
            return

        logger.info(
            "Analysis %s: Phase 2 scoring stage complete (scoring_version=%s, "
            "%d feature(s) pending formula configuration).",
            analysis.id,
            result.scoring_version,
            len(result.unavailable_formula_features),
        )

        # CV + scoring are the currently-implemented "core stages" (Phase
        # 7+'s LLM narrative isn't wired in yet) — transition to `completed`
        # now rather than leaving the row at `processing` forever. See
        # `mark_phase2_processing_complete`'s docstring.
        self._analysis_repository.mark_phase2_processing_complete(analysis)
        logger.info("Analysis %s: completed.", analysis.id)

    def _get_questionnaire_responses(self, questionnaire_response_id: uuid.UUID) -> dict[str, Any]:
        response = self._questionnaire_repository.get_by_id(questionnaire_response_id)
        if response is None:
            raise RuntimeError(
                f"Referenced questionnaire_response {questionnaire_response_id} no longer exists."
            )
        return response.responses
