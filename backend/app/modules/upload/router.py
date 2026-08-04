"""Upload API router — `API_SPEC.md` §8.4-8.5 (TASK-7.6, TASK-7.7)."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.responses import success_response
from app.core.storage.factory import get_storage_backend
from app.db.models.user import User
from app.modules.upload.repository import UploadedImageRepository
from app.modules.upload.schemas import UploadedImageCreatedSchema, UploadedImageStatusSchema
from app.modules.upload.service import UploadService
from app.modules.upload.storage import ImageStorage
from app.modules.user.dependencies import get_current_user

router = APIRouter(prefix="/images", tags=["Upload"])


def get_upload_service(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> UploadService:
    """Provide an `UploadService` bound to the request-scoped DB session and storage backend."""
    backend = get_storage_backend(settings, settings.r2_images_bucket_name)
    return UploadService(UploadedImageRepository(db), ImageStorage(backend))


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    service: UploadService = Depends(get_upload_service),
) -> dict[str, Any]:
    """`POST /api/v1/images/upload` (§8.4) — requires authentication (TASK-5.3).

    Accepts a single `multipart/form-data` file field, validates it in
    memory, and — only when every check passes — stores the file and
    returns `validation_status: 'valid'` with `guideline_checks`.
    Guideline / sanity failures raise `422` with the rejection message
    and per-item outcomes in `errors` (nothing written to R2, no DB row).
    """
    data = await file.read()
    result = service.upload_image(user.id, data, file.content_type or "")
    payload = UploadedImageCreatedSchema.model_validate(result.image).model_dump(mode="json")
    payload["rejection_reason"] = result.image.rejection_reason
    payload["guideline_checks"] = [
        {"id": check.id, "passed": check.passed, "message": check.message}
        for check in result.guideline_checks
    ]
    return success_response(payload, "Image uploaded.")


@router.get("/{image_id}")
def get_image_status(
    image_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: UploadService = Depends(get_upload_service),
) -> dict[str, Any]:
    """`GET /api/v1/images/{id}` (§8.5) — ownership-scoped."""
    image = service.get_image(user.id, image_id)
    payload = UploadedImageStatusSchema.model_validate(image).model_dump(mode="json")
    return success_response(payload, "")
