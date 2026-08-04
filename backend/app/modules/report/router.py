"""Report API router — `API_SPEC.md` §8.11-8.13 (TASK-10.5, TASK-10.6, TASK-10.7).

Also serves the dashboard's report list (TASK-11.1: no separate dashboard
backend module — `API_SPEC.md` §7 explicitly lists no admin/dashboard-only
endpoints).
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.responses import success_response
from app.core.storage.factory import get_storage_backend
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.repository import FacialAnalysisRepository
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

    **Client-directed change (2026-07-30): Gemini removed.** The
    self-hosted Ollama runtime (`Settings.llm_runtime_url`/`llm_model_name`,
    `llama3.2:3b`) is the only enrichment backend. Skipped when
    `report_enrichment_enabled` is false or when `llm_runtime_url` is
    unset; `ReportService` then renders the original persisted analysis
    content. Prefetch after payment absorbs enrichment latency so Download
    stays fast while reports remain detailed.
    """
    if not settings.report_enrichment_enabled or not settings.llm_runtime_url:
        return None
    return LLMClient(
        settings.llm_runtime_url,
        model=settings.llm_model_name,
        timeout_seconds=settings.report_enrichment_ollama_timeout_seconds,
        # The core pipeline's num_predict default (1024) truncates this
        # richer prompt's JSON output — see
        # `Settings.report_enrichment_ollama_num_predict`.
        num_predict=settings.report_enrichment_ollama_num_predict,
    )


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
    )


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
        logger.info(
            "Report %s: prefetch scheduled (report_file=%s).", analysis_id, report_file_id
        )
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
    reports = [
        ReportListItemSchema.model_validate(item).model_dump(mode="json") for item in items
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
        "unlocked_at": analysis.unlocked_at.isoformat() if analysis.unlocked_at else None,
        "schema_version": analysis.schema_version,
        "analysis_content": analysis.analysis_content,
    }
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
