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

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.facial_analysis import FacialAnalysis
from app.modules.analysis.ai.llm_factory import LLMGenerator
from app.modules.analysis.ai.prompt_builder import build_prompt
from app.modules.analysis.ai.response_validator import validate_response
from app.modules.analysis.ai.retry import (
    DEFAULT_BACKOFF_SECONDS,
    LLMStageExhaustedError,
    call_with_retry,
)
from app.modules.analysis.cv.opencv_service import FacialMeasurements
from app.modules.analysis.cv.pipeline import CVError, ModelNotAvailableError, run_cv_pipeline
from app.modules.analysis.repository import FacialAnalysisRepository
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
    ) -> None:
        self._analysis_repository = analysis_repository
        self._questionnaire_repository = questionnaire_repository
        self._image_repository = image_repository
        self._storage = storage
        self._llm_client = llm_client
        self._retry_backoff_seconds = retry_backoff_seconds
        self._retry_sleep = retry_sleep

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
            logger.error(
                "Analysis %s: LLM stage failed unexpectedly.", analysis_id, exc_info=True
            )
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
        image_bytes = self._storage.read(image.storage_reference)
        return run_cv_pipeline(image_bytes)

    def _get_questionnaire_responses(self, questionnaire_response_id: uuid.UUID) -> dict[str, Any]:
        response = self._questionnaire_repository.get_by_id(questionnaire_response_id)
        if response is None:
            raise RuntimeError(
                f"Referenced questionnaire_response {questionnaire_response_id} no longer exists."
            )
        return response.responses
