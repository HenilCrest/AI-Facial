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
from pydantic import BaseModel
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


class CreateAnalysisRequest(BaseModel):
    questionnaire_response_id: uuid.UUID
    uploaded_image_id: uuid.UUID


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
    logger.info("Background pipeline starting for analysis %s", analysis_id)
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


@router.post(
    "/analysis",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(check_analysis_rate_limit)],
)
def create_analysis(
    payload: CreateAnalysisRequest,
    user: User = Depends(get_current_user),
    service: AnalysisService = Depends(get_analysis_service),
) -> dict[str, Any]:
    """`POST /api/v1/analysis` (§8.6) — creates a pending analysis row.

    Does **not** start CV/LLM here. The pipeline runs only after Stripe
    confirms payment (webhook → background task), so the user pays before
    report generation.
    """
    analysis = service.create_analysis(
        user.id, payload.questionnaire_response_id, payload.uploaded_image_id
    )

    data = {
        "id": str(analysis.id),
        "status": analysis.status,
        "created_at": analysis.created_at.isoformat(),
    }
    return success_response(data, "Analysis created. Complete payment to generate your report.")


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
        data["preview"] = {"overall_summary": _PREVIEW_MESSAGE}
    elif analysis.status == "failed":
        data["failure_reason"] = _ANALYSIS_FAILED_MESSAGE

    return success_response(data, "")
