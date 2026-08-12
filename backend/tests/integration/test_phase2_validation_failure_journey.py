"""Validation failure-path E2E test (P2-QA-007, `PHASE2_TASKS.md` §23).

Complements `test_phase2_full_journey.py`'s happy path: automates the
rejected-pose-then-retry journey end-to-end (`PHASE2_PRD.md` §21.4–§21.5)
against the real API and the real validation pipeline — a blank,
faceless image is a genuine, deterministic real-pipeline rejection (no
patching needed, unlike the happy path's turned-pose region check), so
this test exercises `run_pose_validation_pipeline` completely for real in
both directions.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.storage.factory import get_storage_backend
from app.modules.capture.pose_validation import build_pose_validation_config
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.capture.service import CaptureService
from app.modules.capture.storage import PoseImageStorage
from app.modules.user.router import router as auth_router
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes

TEST_SECRET = "test-session-secret"
_SIGNUP_PASSWORD = "correct-horse-battery-staple"


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url="unused-in-these-tests",
        session_secret=TEST_SECRET,
        local_storage_root=str(tmp_path),
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
        r2_images_bucket_name=None,
        r2_reports_bucket_name=None,
    )


@pytest.fixture()
def app(db_session: Session, settings: Settings) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _permissive_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = _permissive_limiter
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(capture_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="https://testserver")


def _sign_up(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"phase2-validation-journey-{uuid.uuid4()}@example.com",
            "password": _SIGNUP_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


def _run_validation_now(
    db_session: Session,
    settings: Settings,
    pose_image_id: uuid.UUID,
    user_id: uuid.UUID,
    image_bytes: bytes,
    mime_type: str,
) -> None:
    """Same-session substitute for the router's `BackgroundTasks` callback.

    The real `BackgroundTasks` callback (`router.py::run_pose_validation_in_background`)
    is passed the already-EXIF-stripped bytes directly by `submit_pose` — it
    never reads from storage (validate-before-upload: nothing is uploaded
    until validation passes). This test-only substitute mirrors that by
    accepting the same bytes the test itself just submitted, rather than
    trying to read them back from `pose_images.storage_reference` (which is
    `None` at this point).
    """
    service = CaptureService(
        db_session,
        PoseCaptureSetRepository(db_session),
        PoseImageRepository(db_session),
        PoseImageStorage(get_storage_backend(settings, settings.r2_images_bucket_name)),
    )
    service.run_validation_pipeline(
        pose_image_id, user_id, image_bytes, mime_type, build_pose_validation_config(settings)
    )


def _pose_image_id(db_session: Session, capture_set_id: str, pose_type: str) -> uuid.UUID:
    slot = PoseImageRepository(db_session).get_slot(uuid.UUID(capture_set_id), pose_type)
    assert slot is not None
    return slot.id


class TestValidationFailureThenRetryJourney:
    def test_a_rejected_pose_shows_guidance_then_succeeds_on_retry(
        self, client: TestClient, db_session: Session, settings: Settings
    ) -> None:
        user_id = uuid.UUID(_sign_up(client))
        capture_set = client.post("/api/v1/capture-sets")
        assert capture_set.status_code == 201, capture_set.text
        capture_set_id = capture_set.json()["data"]["id"]

        # --- 1. Submit a faceless image — a genuine real-pipeline rejection ---
        blank_bytes = make_blank_image_bytes()
        submit = client.put(
            f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE",
            files={"file": ("blank.jpg", blank_bytes, "image/jpeg")},
            data={"capture_source": "upload"},
        )
        assert submit.status_code == 202, submit.text
        assert submit.json()["data"]["status"] == "VALIDATING"

        pose_image_id = _pose_image_id(db_session, capture_set_id, "FRONT_FACE")
        _run_validation_now(db_session, settings, pose_image_id, user_id, blank_bytes, "image/jpeg")

        # --- 2. Rejection surfaces with actionable guidance -------------------
        detail = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")
        assert detail.status_code == 200, detail.text
        detail_data = detail.json()["data"]
        assert detail_data["status"] == "REJECTED"
        assert detail_data["rejection_reason"]
        assert "face_detected" in detail_data["rejection_reason"]
        assert detail_data["user_guidance"], "A rejected slot must carry actionable guidance."
        assert detail_data["validation"]["face_detected"] is False

        progress = client.get(f"/api/v1/capture-sets/{capture_set_id}")
        assert progress.json()["data"]["poses"]["FRONT_FACE"]["status"] == "REJECTED"
        assert progress.json()["data"]["poses_completed"] == 0
        assert progress.json()["data"]["can_start_analysis"] is False

        # --- 3. Retry with a genuinely valid photo — the same upsert contract -
        front_bytes = make_synthetic_face_bytes()
        retry = client.put(
            f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE",
            files={"file": ("front.jpg", front_bytes, "image/jpeg")},
            data={"capture_source": "upload"},
        )
        assert retry.status_code == 202, retry.text
        assert retry.json()["data"]["status"] == "VALIDATING"

        retried_pose_image_id = _pose_image_id(db_session, capture_set_id, "FRONT_FACE")
        _run_validation_now(
            db_session, settings, retried_pose_image_id, user_id, front_bytes, "image/jpeg"
        )

        # --- 4. The slot now resolves VALID, with no trace of the rejection ---
        after_retry = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")
        after_retry_data = after_retry.json()["data"]
        assert after_retry_data["status"] == "VALID"
        assert after_retry_data["rejection_reason"] is None
        assert after_retry_data["validation"]["face_detected"] is True

        final_progress = client.get(f"/api/v1/capture-sets/{capture_set_id}")
        assert final_progress.json()["data"]["poses"]["FRONT_FACE"]["status"] == "VALID"
        assert final_progress.json()["data"]["poses_completed"] == 1
