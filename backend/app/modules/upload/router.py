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
    """`POST /api/v1/images/upload` (§8.4) — guest-compatible.

    Accepts a single `multipart/form-data` file field, validates it, and
    returns the resolved `validation_status` — `'valid'` or `'rejected'`
    (with `rejection_reason`) — since the check is fully synchronous
    (`ARCHITECTURE.md` §5).
    """
    data = await file.read()
    image = service.upload_image(user.id, data, file.content_type or "")
    payload = UploadedImageCreatedSchema.model_validate(image).model_dump(mode="json")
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
