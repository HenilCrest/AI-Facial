"""Capture-set / pose-upload API router — `PHASE2_API_SPEC.md` §4, §6, §10 (P2-API-001–006, 011)."""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.rate_limit import InMemoryRateLimiter, get_pose_upload_rate_limiter
from app.core.responses import success_response
from app.core.storage.factory import get_storage_backend
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.capture.pose_validation import build_pose_validation_config
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.service import CaptureService, CaptureSetView
from app.modules.capture.storage import PoseImageStorage
from app.modules.user.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/capture-sets", tags=["Capture"])


def get_capture_service(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> CaptureService:
    """Provide a `CaptureService` bound to the request-scoped DB session and storage backend."""
    backend = get_storage_backend(settings, settings.r2_images_bucket_name)
    return CaptureService(
        db,
        PoseCaptureSetRepository(db),
        PoseImageRepository(db),
        PoseImageStorage(backend),
    )


_shared_pose_upload_rate_limiter: InMemoryRateLimiter | None = None


def get_pose_upload_rate_limiter_dependency(
    settings: Settings = Depends(get_settings),
) -> InMemoryRateLimiter:
    """Return the process-wide pose-upload rate limiter, built once (P2-API-011).

    Same singleton-plus-dependency-override pattern as
    `analysis/router.py::get_analysis_rate_limiter_dependency` — a fresh
    limiter per request would never accumulate any state.
    """
    global _shared_pose_upload_rate_limiter
    if _shared_pose_upload_rate_limiter is None:
        _shared_pose_upload_rate_limiter = get_pose_upload_rate_limiter(settings)
    return _shared_pose_upload_rate_limiter


def check_pose_upload_rate_limit(
    request: Request,
    limiter: InMemoryRateLimiter = Depends(get_pose_upload_rate_limiter_dependency),
) -> None:
    """Rate-limit `PUT .../poses/{poseType}` by caller IP (P2-API-011)."""
    client_key = request.client.host if request.client else "unknown"
    limiter.check(client_key)


def run_pose_validation_in_background(
    pose_image_id: uuid.UUID,
    user_id: uuid.UUID,
    image_bytes: bytes,
    mime_type: str,
    settings: Settings,
) -> None:
    """Run Phase 4's validation pipeline on its own DB session (P2-VAL-002–007).

    Mirrors `analysis/router.py::run_pipeline_in_background`'s pattern: by
    the time a `BackgroundTasks` callback runs, the route's own
    `Depends(get_db)` session has already been committed and closed, so
    this opens a fresh session it fully owns. Never lets an exception
    escape — this runs with no caller left to receive it.

    `image_bytes` is carried over from `submit_pose` (validate-before-upload:
    nothing was written to R2 by the request itself) — `run_validation_pipeline`
    only uploads to R2 once CV validation has passed.
    """
    session = SessionLocal()
    try:
        backend = get_storage_backend(settings, settings.r2_images_bucket_name)
        service = CaptureService(
            session,
            PoseCaptureSetRepository(session),
            PoseImageRepository(session),
            PoseImageStorage(backend),
        )
        config = build_pose_validation_config(settings)
        service.run_validation_pipeline(pose_image_id, user_id, image_bytes, mime_type, config)
    except Exception:
        logger.exception(
            "Pose validation background task crashed unexpectedly for slot %s.", pose_image_id
        )
        session.rollback()
    finally:
        session.close()


def _summary_payload(view: CaptureSetView) -> dict[str, Any]:
    """`§4.2` create-response shape — no `poses`/`can_start_analysis`."""
    return {
        "id": str(view.id),
        "status": view.status,
        "poses_completed": view.poses_completed,
        "poses_total": view.poses_total,
        "created_at": view.created_at.isoformat(),
    }


def _progress_payload(view: CaptureSetView) -> dict[str, Any]:
    """`§4.4` state-plus-progress shape."""
    return {
        "id": str(view.id),
        "status": view.status,
        "poses_completed": view.poses_completed,
        "poses_total": view.poses_total,
        "can_start_analysis": view.can_start_analysis,
        "poses": {
            pose_type: {
                "status": slot.status,
                "capture_source": slot.capture_source,
                "rejection_reason": slot.rejection_reason,
                "validated_at": slot.validated_at.isoformat() if slot.validated_at else None,
            }
            for pose_type, slot in (view.poses or {}).items()
        },
    }


@router.post("")
def create_capture_set(
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
) -> JSONResponse:
    """`POST /api/v1/capture-sets` (§4.2).

    Returns `201` for a genuinely new capture set, `200` with the existing
    `in_progress` set otherwise (single-active-capture-set business rule —
    application-level only, BLK-03). No `status_code=` on the decorator
    since the code varies per call — set explicitly on the response below.
    """
    capture_set, created = service.create_or_resume_capture_set(user.id)
    payload = _summary_payload(service.build_summary_view(capture_set))
    message = "Capture set created." if created else "Resuming your existing capture set."
    body = success_response(payload, message)
    return JSONResponse(
        content=body,
        status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@router.get("/active")
def get_active_capture_set(
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
) -> dict[str, Any]:
    """`GET /api/v1/capture-sets/active` (§4.3) — resume-flow lookup."""
    capture_set = service.get_active_capture_set(user.id)
    if capture_set is None:
        return success_response(None, "")
    payload = _progress_payload(service.build_progress_view(capture_set))
    return success_response(payload, "")


@router.get("/{capture_set_id}")
def get_capture_set(
    capture_set_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
) -> dict[str, Any]:
    """`GET /api/v1/capture-sets/{id}` (§4.4) — state + derived progress."""
    capture_set = service.get_owned_capture_set(user.id, capture_set_id)
    payload = _progress_payload(service.build_progress_view(capture_set))
    return success_response(payload, "")


@router.put(
    "/{capture_set_id}/poses/{pose_type}",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(check_pose_upload_rate_limit)],
)
async def submit_pose(
    capture_set_id: uuid.UUID,
    pose_type: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    capture_source: str = Form(...),
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """`PUT /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (§6.2).

    Single upsert contract serving initial upload, replace, recapture, and
    re-upload for one pose slot (§6.3 — no separate endpoints for those).
    Schedules Phase 4's async validation pipeline (P2-VAL-002–007) to run
    after this response is sent — the client polls `GET .../poses/{poseType}`
    to observe the `VALIDATING -> VALID`/`REJECTED` transition, per §10's
    "async validation pipeline the capture UI polls". Nothing is uploaded
    to R2 by this request itself — `submit_pose` only records the slot as
    `VALIDATING`; the background task uploads only once validation passes.
    """
    data = await file.read()
    result = service.submit_pose(
        user.id, capture_set_id, pose_type, capture_source, data, file.content_type or ""
    )
    background_tasks.add_task(
        run_pose_validation_in_background,
        result.pose_image_id,
        user.id,
        result.clean_bytes,
        result.mime_type,
        settings,
    )
    payload = {
        "capture_set_id": str(result.capture_set_id),
        "pose_type": result.pose_type,
        "status": result.status,
        "capture_source": result.capture_source,
    }
    return success_response(payload, "Pose image submitted for validation.")


@router.get("/{capture_set_id}/poses/{pose_type}")
def get_pose_detail(
    capture_set_id: uuid.UUID,
    pose_type: str,
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
) -> dict[str, Any]:
    """`GET /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (§6.4) — single-slot detail."""
    result = service.get_pose_detail(user.id, capture_set_id, pose_type)
    payload = {
        "pose_type": result.pose_type,
        "status": result.status,
        "capture_source": result.capture_source,
        "rejection_reason": result.rejection_reason,
        "validation": result.validation,
        "user_guidance": result.user_guidance,
        "validated_at": result.validated_at.isoformat() if result.validated_at else None,
    }
    return success_response(payload, "")


@router.delete("/{capture_set_id}/poses/{pose_type}")
def remove_pose(
    capture_set_id: uuid.UUID,
    pose_type: str,
    user: User = Depends(get_current_user),
    service: CaptureService = Depends(get_capture_service),
) -> dict[str, Any]:
    """`DELETE /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (§10.1) — remove pose."""
    result = service.remove_pose(user.id, capture_set_id, pose_type)
    payload = {
        "capture_set_id": str(result.capture_set_id),
        "pose_type": result.pose_type,
        "status": result.status,
    }
    return success_response(payload, "Pose removed.")
