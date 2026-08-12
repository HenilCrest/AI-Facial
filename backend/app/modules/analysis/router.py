"""Analysis API router — `API_SPEC.md` §8.6-8.7 (TASK-8.10, TASK-8.11, TASK-8.12).

No `schemas.py` in this module (unlike upload/questionnaire) — the three
polymorphic `GET` response shapes (pending/processing, completed, failed)
don't share enough structure to justify one Pydantic response model, so
each is built directly as a plain dict here.
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, model_validator
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.rate_limit import InMemoryRateLimiter, get_analysis_rate_limiter
from app.core.responses import success_response
from app.core.storage.factory import get_storage_backend
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.analysis.ai.llm_factory import build_analysis_llm
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.capture.capture_model import PHASE2, derive_capture_model
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository
from app.modules.user.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Analysis"])

# The exact shape of `preview` is explicitly 🔴 unspecified by any source
# document beyond "a preview/teaser may be shown" (API_SPEC.md §8.7
# Business Rules) — this fixed line is a placeholder pending product sign-off.
_PREVIEW_MESSAGE = (
    "Your analysis is ready. Unlock your full report to see detailed "
    "results across all 11 feature areas."
)
_ANALYSIS_FAILED_MESSAGE = "Analysis could not be completed. Please try again."
_PHASE2_ANALYSIS_EXISTS_MESSAGE = "Analysis already exists for this capture set."


class CreateAnalysisRequest(BaseModel):
    """`POST /api/v1/analysis` body — legacy (unchanged) or Phase 2 (`PHASE2_API_SPEC.md` §12.2)."""

    questionnaire_response_id: uuid.UUID
    uploaded_image_id: uuid.UUID | None = None
    pose_capture_set_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _exactly_one_input(self) -> "CreateAnalysisRequest":
        provided = [self.uploaded_image_id is not None, self.pose_capture_set_id is not None]
        if sum(provided) != 1:
            raise ValueError(
                "Exactly one of uploaded_image_id or pose_capture_set_id must be provided."
            )
        return self


def get_analysis_service(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> AnalysisService:
    """Provide an `AnalysisService` bound to the request-scoped DB session.

    Only used for the request-scoped work (input validation + status
    reads) — the background pipeline run uses its own session, built
    separately in `_run_pipeline_in_background`.
    """
    backend = get_storage_backend(settings, settings.r2_images_bucket_name)
    return AnalysisService(
        analysis_repository=FacialAnalysisRepository(db),
        questionnaire_repository=QuestionnaireRepository(db),
        image_repository=UploadedImageRepository(db),
        storage=backend,
        llm_client=build_analysis_llm(settings),
        db=db,
        capture_set_repository=PoseCaptureSetRepository(db),
        pose_image_repository=PoseImageRepository(db),
        settings=settings,
    )


_shared_analysis_rate_limiter: InMemoryRateLimiter | None = None


def get_analysis_rate_limiter_dependency(
    settings: Settings = Depends(get_settings),
) -> InMemoryRateLimiter:
    """Return the process-wide analysis rate limiter, built once (TASK-8.12).

    Deliberately a singleton — a fresh limiter per request would never
    accumulate any state, defeating rate limiting entirely. Tests override
    this whole dependency (not the limiter instance directly) so a
    dedicated rate-limit test's low threshold doesn't leak into every
    other router test sharing the same `TestClient` IP key.
    """
    global _shared_analysis_rate_limiter
    if _shared_analysis_rate_limiter is None:
        _shared_analysis_rate_limiter = get_analysis_rate_limiter(settings)
    return _shared_analysis_rate_limiter


def check_analysis_rate_limit(
    request: Request,
    limiter: InMemoryRateLimiter = Depends(get_analysis_rate_limiter_dependency),
) -> None:
    """Rate-limit `POST /api/v1/analysis` by caller IP (`ARCHITECTURE.md` §9)."""
    client_key = request.client.host if request.client else "unknown"
    limiter.check(client_key)


def run_pipeline_in_background(analysis_id: uuid.UUID, settings: Settings) -> None:
    """Run the full pipeline on its own DB session, independent of the request's.

    By the time a `BackgroundTasks` callback runs, the route's own
    `Depends(get_db)` session has *already* been committed and closed
    (verified empirically against this FastAPI/Starlette version: yield
    dependencies exit before background tasks run) — so this opens a
    fresh session it fully owns, rather than reusing one that's no longer
    open. Never lets an exception escape: this runs with no caller left to
    receive it, so an unexpected bug is logged here or it is lost entirely.

    Scheduled from the payment webhook after a succeeded checkout — not
    from `POST /analysis` — so CV + LLM work only starts once payment is
    confirmed. After a successful completion, also prefetches the PDF
    (enrichment + render) so Download is ready before the user clicks it.
    """
    print(f"[Pipeline] START analysis_id={analysis_id}", flush=True)
    # P2-OBS-001: `payment_state` dimension — this entrypoint only ever
    # runs once the payment webhook has confirmed a succeeded checkout
    # (see docstring above), so that's the payment state for every log
    # line this background task and everything it calls produce.
    logger.info(
        "Background pipeline starting for analysis %s (payment_state=confirmed).", analysis_id
    )
    completed = False
    session = SessionLocal()
    try:
        backend = get_storage_backend(settings, settings.r2_images_bucket_name)
        llm_client = build_analysis_llm(settings)
        print(
            f"[Pipeline] LLM client={type(llm_client).__name__} model={settings.llm_model_name}",
            flush=True,
        )
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(session),
            questionnaire_repository=QuestionnaireRepository(session),
            image_repository=UploadedImageRepository(session),
            storage=backend,
            llm_client=llm_client,
            db=session,
            capture_set_repository=PoseCaptureSetRepository(session),
            pose_image_repository=PoseImageRepository(session),
            settings=settings,
        )
        service.run_pipeline(analysis_id)
        session.commit()
        print(f"[Pipeline] DONE analysis_id={analysis_id}", flush=True)

        analysis = FacialAnalysisRepository(session).get_by_id(analysis_id)
        completed = analysis is not None and analysis.status == "completed"
        if not completed:
            logger.info(
                "Analysis %s: skipping PDF prefetch (status=%s).",
                analysis_id,
                getattr(analysis, "status", None),
            )
    except Exception:
        print(f"[Pipeline] CRASH analysis_id={analysis_id}", flush=True)
        logger.exception("Analysis %s: background pipeline task crashed unexpectedly.", analysis_id)
        session.rollback()
    finally:
        session.close()

    # Prefetch outside the pipeline try/except so a PDF failure cannot be
    # mis-logged as a pipeline crash after analysis_content is already saved.
    if completed:
        try:
            from app.modules.report.router import prefetch_report_pdf

            print(f"[Pipeline] PDF prefetch START analysis_id={analysis_id}", flush=True)
            prefetch_report_pdf(analysis_id, settings)
            print(f"[Pipeline] PDF prefetch DONE analysis_id={analysis_id}", flush=True)
        except Exception:
            logger.exception(
                "Analysis %s: PDF prefetch crashed unexpectedly (analysis content is safe).",
                analysis_id,
            )

        # P2-BA-002: Before/After is a branch off the finished report, run
        # after the PDF prefetch so enriched `analysis_content` (with
        # recommendations, P2-RPT-007) is available for eligibility
        # determination. Its own try/except, same isolation posture as the
        # PDF prefetch above — a Before/After failure must never be
        # mis-logged as (or affect) the base pipeline (P2-BA-009).
        try:
            from app.modules.analysis.before_after_generation import (
                generate_before_after_for_analysis,
            )

            generate_before_after_for_analysis(analysis_id, settings)
        except Exception:
            logger.exception(
                "Analysis %s: Before/After generation branch crashed unexpectedly "
                "(analysis content and report are unaffected).",
                analysis_id,
            )


@router.post(
    "/analysis",
    dependencies=[Depends(check_analysis_rate_limit)],
)
def create_analysis(
    payload: CreateAnalysisRequest,
    user: User = Depends(get_current_user),
    service: AnalysisService = Depends(get_analysis_service),
) -> JSONResponse:
    """`POST /api/v1/analysis` (§8.6, extended by `PHASE2_API_SPEC.md` §12.2).

    Does **not** start CV/LLM here. The pipeline runs only after Stripe
    confirms payment (webhook → background task), so the user pays before
    report generation. No `status_code=` on the decorator: the legacy
    path always returns `202`, but the Phase 2 path returns `200` on an
    idempotent replay (a second call for an already-frozen capture set) —
    set explicitly on the response below.
    """
    if payload.uploaded_image_id is not None:
        analysis = service.create_analysis(
            user.id, payload.questionnaire_response_id, payload.uploaded_image_id
        )
        data = {
            "id": str(analysis.id),
            "status": analysis.status,
            "created_at": analysis.created_at.isoformat(),
        }
        body = success_response(data, "Analysis created. Complete payment to generate your report.")
        return JSONResponse(content=body, status_code=status.HTTP_202_ACCEPTED)

    assert payload.pose_capture_set_id is not None  # enforced by CreateAnalysisRequest validator
    analysis, created = service.create_phase2_analysis(
        user.id, payload.questionnaire_response_id, payload.pose_capture_set_id
    )
    data = {
        "id": str(analysis.id),
        "status": analysis.status,
        "created_at": analysis.created_at.isoformat(),
    }
    if created:
        body = success_response(data, "Analysis created. Complete payment to generate your report.")
        return JSONResponse(content=body, status_code=status.HTTP_202_ACCEPTED)
    body = success_response(data, _PHASE2_ANALYSIS_EXISTS_MESSAGE)
    return JSONResponse(content=body, status_code=status.HTTP_200_OK)


@router.get("/analysis/{analysis_id}")
def get_analysis_status(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: AnalysisService = Depends(get_analysis_service),
) -> dict[str, Any]:
    """`GET /api/v1/analysis/{id}` (§8.7) — status polling.

    Never returns full `measurements`/`analysis_content` — only a
    `preview` once `completed`, enforcing the payment-gate boundary at
    the API layer (full content is exclusively `GET /api/v1/reports/{id}`,
    Phase 10).
    """
    analysis = service.get_status(user.id, analysis_id)

    data: dict[str, Any] = {
        "id": str(analysis.id),
        "status": analysis.status,
        "is_unlocked": analysis.is_unlocked,
    }
    if analysis.status == "completed":
        preview: dict[str, Any] = {"overall_summary": _PREVIEW_MESSAGE}
        # `PHASE2_API_SPEC.md` §13.1: overall_score/confidence/scoring_version
        # are shown pre-payment for a completed Phase 2 analysis, entirely
        # omitted (not null placeholders) otherwise — including a Phase 2
        # analysis whose scoring hasn't been computed yet (Phase 5+, not
        # yet built), so the field only ever appears once genuinely populated.
        if derive_capture_model(analysis) == PHASE2 and analysis.overall_score is not None:
            preview["overall_score"] = float(analysis.overall_score)
            preview["overall_confidence"] = analysis.overall_confidence
            preview["scoring_version"] = analysis.scoring_version
        data["preview"] = preview
    elif analysis.status == "failed":
        data["failure_reason"] = _ANALYSIS_FAILED_MESSAGE

    return success_response(data, "")
