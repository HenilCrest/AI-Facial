"""Report API router — `API_SPEC.md` §8.11-8.13 (TASK-10.5, TASK-10.6, TASK-10.7).

Also serves the dashboard's report list (TASK-11.1: no separate dashboard
backend module — `API_SPEC.md` §7 explicitly lists no admin/dashboard-only
endpoints).
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.rate_limit import InMemoryRateLimiter, get_before_after_retry_rate_limiter
from app.core.responses import success_response
from app.core.storage.factory import get_storage_backend
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.analysis.ai.llm_factory import build_enrichment_llm
from app.modules.analysis.before_after_generation import run_attempt as run_before_after_attempt
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.feature_scores import to_public_view
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.capture_model import derive_capture_model
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.enrichment import SupportsGenerate
from app.modules.report.repository import ReportFileRepository
from app.modules.report.schemas import ReportListItemSchema
from app.modules.report.service import ReportFileMissingError, ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from app.modules.user.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reports", tags=["Report"])

# Open Item — API_SPEC.md §16 item 7 ("pagination defaults... not specified
# by any source document"); resolved default per TASK-10.5's acceptance
# criteria, tunable here without a code change (matching the treatment of
# every other unconfirmed threshold in `core/config.py`).
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

_DOWNLOAD_FILENAME = "facial-analysis-report.pdf"


def _build_enrichment_client(settings: Settings) -> SupportsGenerate | None:
    """Build the report content-enrichment generator, or `None` to skip it.

    Self-hosted Ollama (`Settings.llm_runtime_url`/`llm_model_name`,
    `llama3.2:3b`) is the enrichment backend by default (Gemini removed
    2026-07-30, client-directed) — or the optional hosted API
    (`llm_factory.build_enrichment_llm`) when `settings.llm_use_hosted_api`
    is true. Skipped when `report_enrichment_enabled` is false, or when the
    selected backend has no credentials configured (`llm_runtime_url` unset
    for Ollama, `llm_hosted_api_key` unset for the hosted API); `ReportService`
    then renders the original persisted analysis content. Prefetch after
    payment absorbs enrichment latency so Download stays fast while reports
    remain detailed.
    """
    if not settings.report_enrichment_enabled:
        return None
    if settings.llm_use_hosted_api:
        if not settings.llm_hosted_api_key:
            return None
    elif not settings.llm_runtime_url:
        return None
    return build_enrichment_llm(settings)


def get_report_service(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> ReportService:
    """Provide a `ReportService` bound to the request-scoped DB session."""
    backend = get_storage_backend(settings, settings.r2_reports_bucket_name)
    image_backend = get_storage_backend(settings, settings.r2_images_bucket_name)
    return ReportService(
        analysis_repository=FacialAnalysisRepository(db),
        report_file_repository=ReportFileRepository(db),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db),
        image_storage=image_backend,
        questionnaire_repository=QuestionnaireRepository(db),
        enrichment_client=_build_enrichment_client(settings),
        derived_asset_repository=AnalysisDerivedAssetRepository(db),
        pose_image_repository=PoseImageRepository(db),
        before_after_repository=BeforeAfterAssetRepository(db),
    )


_shared_before_after_retry_rate_limiter: InMemoryRateLimiter | None = None


def get_before_after_retry_rate_limiter_dependency(
    settings: Settings = Depends(get_settings),
) -> InMemoryRateLimiter:
    """Return the process-wide Before/After retry rate limiter, built once
    (P2-BA-010) — mirrors `analysis/router.py`'s singleton pattern for the
    same "a fresh limiter per request never accumulates state" reason.
    """
    global _shared_before_after_retry_rate_limiter
    if _shared_before_after_retry_rate_limiter is None:
        _shared_before_after_retry_rate_limiter = get_before_after_retry_rate_limiter(settings)
    return _shared_before_after_retry_rate_limiter


def check_before_after_retry_rate_limit(
    request: Request,
    limiter: InMemoryRateLimiter = Depends(get_before_after_retry_rate_limiter_dependency),
) -> None:
    """Rate-limit `POST .../before-after/{feature}/retry` by caller IP (P2-BA-010)."""
    client_key = request.client.host if request.client else "unknown"
    limiter.check(client_key)


def _run_render_in_background(
    report_file_id: uuid.UUID, analysis_id: uuid.UUID, settings: Settings
) -> None:
    """Render the PDF on its own DB session, independent of the request's.

    Mirrors `analysis/router.py::_run_pipeline_in_background`: by the time a
    `BackgroundTasks` callback runs, the route's own `Depends(get_db)`
    session has already committed and closed, so this opens a fresh one it
    fully owns. Never lets an exception escape — this runs with no caller
    left to receive it.
    """
    session = SessionLocal()
    try:
        backend = get_storage_backend(settings, settings.r2_reports_bucket_name)
        image_backend = get_storage_backend(settings, settings.r2_images_bucket_name)
        service = ReportService(
            analysis_repository=FacialAnalysisRepository(session),
            report_file_repository=ReportFileRepository(session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(session),
            image_storage=image_backend,
            questionnaire_repository=QuestionnaireRepository(session),
            enrichment_client=_build_enrichment_client(settings),
            # Phase 13 (P2-PDF-002/004/005): without these, the PDF's Phase
            # 2 pose gallery / derived evidence / Before/After blocks would
            # silently degrade to empty on every render — this session is
            # this task's own, independent of the request-scoped one
            # `get_report_service` builds, so it needs the same three
            # repositories wired in here too.
            derived_asset_repository=AnalysisDerivedAssetRepository(session),
            pose_image_repository=PoseImageRepository(session),
            before_after_repository=BeforeAfterAssetRepository(session),
        )
        service.render_and_store(report_file_id, analysis_id)
        session.commit()
    except Exception:
        logger.exception("Report %s: background render task crashed unexpectedly.", analysis_id)
        session.rollback()
    finally:
        session.close()


def prefetch_report_pdf(analysis_id: uuid.UUID, settings: Settings) -> None:
    """Start PDF generation as soon as analysis content exists (post-payment).

    Called from `analysis/router.py::run_pipeline_in_background` after a
    successful CV+LLM run — so enrichment + PDF render finish while the
    user is viewing the on-screen report, and `GET .../download` usually
    returns a ready PDF on the first click (no wait). Skips when a
    `generated` or in-flight `pending` row already exists. Never raises.
    """
    from app.modules.report.pdf_generator import TEMPLATE_VERSION

    session = SessionLocal()
    report_file_id: uuid.UUID | None = None
    try:
        report_repo = ReportFileRepository(session)
        if report_repo.get_latest_generated(analysis_id) is not None:
            logger.info("Report %s: PDF already generated; skipping prefetch.", analysis_id)
            return
        latest = report_repo.get_latest(analysis_id)
        if latest is not None and latest.status == "pending":
            logger.info("Report %s: PDF render already pending; skipping prefetch.", analysis_id)
            return
        pending = report_repo.create_pending(
            facial_analysis_id=analysis_id, template_version=TEMPLATE_VERSION
        )
        session.commit()
        report_file_id = pending.id
        logger.info("Report %s: prefetch scheduled (report_file=%s).", analysis_id, report_file_id)
    except Exception:
        logger.exception("Report %s: failed to schedule PDF prefetch.", analysis_id)
        session.rollback()
        return
    finally:
        session.close()

    if report_file_id is not None:
        _run_render_in_background(report_file_id, analysis_id, settings)


@router.get("")
def list_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> dict[str, Any]:
    """`GET /api/v1/reports` (§8.11) — the caller's own reports, most-recent-first."""
    items, total = service.list_reports(user.id, page, page_size)
    unlocked_count = service.count_unlocked_reports(user.id)
    before_after_available_ids = service.get_before_after_availability(items)
    subject_names = service.get_subject_names(items)
    reports = [
        ReportListItemSchema(
            id=item.id,
            status=item.status,
            is_unlocked=item.is_unlocked,
            created_at=item.created_at,
            capture_model=derive_capture_model(item),
            overall_score=float(item.overall_score) if item.overall_score is not None else None,
            before_after_available=item.id in before_after_available_ids,
            subject_name=subject_names.get(item.id),
        ).model_dump(mode="json")
        for item in items
    ]
    data = {
        "reports": reports,
        "page": page,
        "page_size": page_size,
        "total": total,
        # Additive dashboard summary fields (client-directed 2026-08-04).
        "unlocked_count": unlocked_count,
        "locked_count": max(total - unlocked_count, 0),
    }
    return success_response(data, "")


@router.get("/{analysis_id}")
def get_report(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> dict[str, Any]:
    """`GET /api/v1/reports/{id}` (§8.12) — full content once unlocked, or locked-state `200`.

    The single enforcement point for "no report content is served without
    a confirmed payment" (`ARCHITECTURE.md` §4.7) — a locked analysis is a
    normal `200`, never an error, since the resource legitimately exists
    in a locked state.
    """
    analysis = service.get_report_detail(user.id, analysis_id)

    if not analysis.is_unlocked:
        data = {"id": str(analysis.id), "is_unlocked": False, "analysis_content": None}
        return success_response(data, "")

    data = {
        "id": str(analysis.id),
        "is_unlocked": True,
        "capture_model": derive_capture_model(analysis),
        "unlocked_at": analysis.unlocked_at.isoformat() if analysis.unlocked_at else None,
        "schema_version": analysis.schema_version,
        "analysis_content": analysis.analysis_content,
    }
    # `PHASE2_API_SPEC.md` §15.2: `scoring` is embedded here (post-payment
    # only, matching the rest of this response) and only for a Phase 2
    # analysis whose scoring stage has actually run — `feature_scores` is
    # still null for a legacy Phase 1 row or a Phase 2 row Phase 6 hasn't
    # reached yet, so the field is omitted entirely rather than a null
    # placeholder (P2-SCORE-009).
    if analysis.feature_scores is not None:
        data["scoring"] = {
            "overall_score": (
                float(analysis.overall_score) if analysis.overall_score is not None else None
            ),
            "overall_confidence": analysis.overall_confidence,
            "overall_score_contributing_features": analysis.overall_score_contributing_features
            or [],
            "scoring_version": analysis.scoring_version,
            "feature_scores": to_public_view(analysis.feature_scores),
        }
    # Phase 9 (P2-DERIV-004): `visual_evidence.derived` — post-payment only,
    # matching every other Phase 2 field in this response. Only the
    # `derived` (crops/annotations) half of `PHASE2_API_SPEC.md` §19.1's
    # `visual_evidence` shape; `.poses` (original pose evidence) is not
    # wired by this phase's task set (`PHASE2_TASKS.md` §15) and stays
    # absent until whichever task takes it on.
    if analysis.pose_capture_set_id is not None:
        derived = service.get_visual_evidence_derived(user.id, analysis_id)
        data["visual_evidence"] = {"derived": derived}
        # `PHASE2_API_SPEC.md` §18.1: `before_after_available_features` is
        # post-payment only (P2-PAY-002) and, like `visual_evidence`, only
        # meaningful for a Phase 2 analysis — Before/After generation is
        # keyed off pose images that only exist for `capture_model: phase2`.
        data["before_after_available_features"] = service.get_before_after_available_features(
            user.id, analysis_id
        )
    return success_response(data, "")


@router.get("/{analysis_id}/photo")
def get_report_photo(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> Response:
    """`GET /api/v1/reports/{id}/photo` (§8.14) — the caller's own uploaded photo.

    Displayed at the top of the on-screen report (docs/report/
    REPORT_DESIGN_SPEC.md), gated identically to the PDF download (ownership
    + `is_unlocked`) since it's part of the same paid report experience.
    """
    image_bytes, mime_type = service.get_report_photo(user.id, analysis_id)
    return Response(content=image_bytes, status_code=status.HTTP_200_OK, media_type=mime_type)


@router.get("/{analysis_id}/photo/{feature_key}")
def get_report_feature_photo(
    analysis_id: uuid.UUID,
    feature_key: str,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> Response:
    """`GET /api/v1/reports/{id}/photo/{feature_key}` (§8.15) — a close-up
    crop of one feature area (e.g. `eyes`) from the caller's own uploaded
    photo, for that area's on-screen report section.

    Same crop `image_crops.py` has generated for the PDF since the
    post-Phase-10 image-crops change — exposed here for the on-screen
    report too, gated identically to `/photo` (ownership + `is_unlocked`).
    """
    crop_bytes = service.get_report_feature_photo(user.id, analysis_id, feature_key)
    return Response(content=crop_bytes, status_code=status.HTTP_200_OK, media_type="image/png")


@router.get("/{analysis_id}/before-after")
def get_before_after(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> dict[str, Any]:
    """`GET /api/v1/reports/{id}/before-after` (P2-BA-008, `PHASE2_API_SPEC.md`
    §20.2) — per-feature Before/After status. Does not require
    `is_unlocked = true` to call; the locked-state response is deliberately
    minimized (§20.2).
    """
    before_after = service.get_before_after_status(user.id, analysis_id)
    return success_response({"before_after": before_after}, "")


@router.post(
    "/{analysis_id}/before-after/{feature}/retry",
    dependencies=[Depends(check_before_after_retry_rate_limit)],
)
def retry_before_after(
    analysis_id: uuid.UUID,
    feature: str,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """`POST /api/v1/reports/{id}/before-after/{feature}/retry` (P2-BA-010,
    `PHASE2_API_SPEC.md` §20.3-§20.4) — re-attempt a `failed` generation.

    Does not require `is_unlocked = true` (register BLK-24). Returns `202`
    for a genuine new attempt, or `200` if a `generating` attempt for this
    feature already exists (idempotent no-op) — exactly one background
    generation run is scheduled per new attempt.
    """
    state = service.request_before_after_retry(user.id, analysis_id, feature)

    if state.just_created:
        background_tasks.add_task(run_before_after_attempt, state.asset_id, settings)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=success_response(
                {"feature": state.feature, "status": state.status}, "Retry requested."
            ),
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=success_response(
            {"feature": state.feature, "status": state.status},
            "A retry for this feature is already in progress.",
        ),
    )


@router.get("/{analysis_id}/download")
def download_report(
    analysis_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
    settings: Settings = Depends(get_settings),
) -> Response:
    """`GET /api/v1/reports/{id}/download` (§8.13) — the branded PDF.

    Preferentially serves a PDF already prefetched after payment (pipeline
    complete → `prefetch_report_pdf`). If none is ready yet, starts
    generate-on-demand and returns `202` until the background render
    finishes — same contract as before.
    """
    state = service.get_download(user.id, analysis_id)

    if state.status == "pending":
        # Exactly one background render is scheduled per generation cycle
        # — only the call that actually created the `pending` row (see
        # `ReportService.get_download`'s `just_created`), not every poll
        # that later observes the same in-progress row.
        if state.just_created:
            background_tasks.add_task(
                _run_render_in_background, state.report_file.id, analysis_id, settings
            )
        data = {"status": "pending"}
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=success_response(
                data, "Your PDF is being generated. Please try again shortly."
            ),
        )

    try:
        pdf_bytes = service.read_pdf_bytes(state.report_file)
    except ReportFileMissingError as exc:
        data = {"status": "pending"}
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=success_response(data, str(exc)),
        )

    return Response(
        content=pdf_bytes,
        status_code=status.HTTP_200_OK,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_DOWNLOAD_FILENAME}"'},
    )
