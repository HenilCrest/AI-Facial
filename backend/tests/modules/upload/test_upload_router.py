"""API tests for the upload router (TASK-7.6, TASK-7.7).

Mirrors the app-under-test pattern in
`tests/modules/questionnaire/test_questionnaire_router.py`: a minimal
FastAPI app mounting only the router under test, real exception handlers,
and `get_db`/`get_settings` overridden onto the transactional `db_session`
fixture and a `tmp_path`-scoped storage root.

R2 fields are explicitly nulled out below via constructor kwargs — the
only override with high enough precedence to matter here. `app/db/session.py`
calls `load_dotenv()` at import time, so by the time these tests run,
`backend/.env`'s real R2 credentials already sit in `os.environ`; passing
`_env_file=None` alone does *not* help, since pydantic-settings still
reads `os.environ` regardless. Without the explicit `None`s, these tests
would silently write real objects to the real R2 bucket instead of the
local `tmp_path` fixture (`CODING_STANDARDS.md` §15: external calls must
be mocked/faked, never live in tests) — this happened once already
(caught while verifying this exact wiring) and was cleaned up manually.

TASK-5.3: `POST /images/upload` and `GET /images/{id}` are no longer
guest-compatible (`API_SPEC.md` §4) — every test authenticates explicitly
via `_authenticate` (a direct `User` row + pinned session token, same
pattern `tests/modules/analysis/test_analysis_router.py` already uses)
rather than relying on a bootstrap side effect of the first call.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import issue_session_token
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.upload.guideline_checks import GuidelineCheck, GuidelineEvaluation
from app.modules.upload.router import router as upload_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.upload.conftest import make_image_bytes

TEST_SECRET = "test-session-secret"


def _all_pass_evaluation() -> GuidelineEvaluation:
    return GuidelineEvaluation(
        checks=tuple(
            GuidelineCheck(id=item_id, passed=True, message=None)
            for item_id in (
                "facing",
                "lighting",
                "framing",
                "clear",
                "expression",
                "distance",
            )
        ),
        rejection_reason=None,
    )


@pytest.fixture()
def pass_guidelines() -> Iterator[None]:
    """Blank fixture images have no face — stub guideline checks for 'valid' paths."""
    with patch(
        "app.modules.upload.service.evaluate_photo_guidelines",
        return_value=_all_pass_evaluation(),
    ):
        yield


@pytest.fixture()
def app(db_session: Session, tmp_path: Path) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return Settings(
            _env_file=None,
            database_url="unused-in-these-tests",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
        )

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.include_router(upload_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate(client: TestClient, db_session: Session) -> uuid.UUID:
    """Create a `User` row and pin a valid session cookie for it directly."""
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _upload(client: TestClient, data: bytes, content_type: str = "image/jpeg"):
    return client.post("/api/v1/images/upload", files={"file": ("photo.jpg", data, content_type)})


class TestUploadImage:
    def test_valid_image_returns_201(
        self, client: TestClient, db_session: Session, pass_guidelines: None
    ) -> None:
        _authenticate(client, db_session)

        response = _upload(client, make_image_bytes(400, 400, "JPEG"))

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["data"]["validation_status"] == "valid"
        assert body["data"]["mime_type"] == "image/jpeg"
        assert body["data"]["file_size_bytes"] > 0
        assert body["data"]["guideline_checks"]
        assert all(item["passed"] for item in body["data"]["guideline_checks"])

    def test_too_small_image_returns_422_without_persisting(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        before = (
            db_session.query(UploadedImage).filter(UploadedImage.user_id == user_id).count()
        )

        response = _upload(client, make_image_bytes(10, 10, "JPEG"))

        assert response.status_code == 422
        body = response.json()
        assert body["success"] is False
        assert body["message"]
        assert body["errors"]
        assert all(item["code"] == "guideline_failed" for item in body["errors"])
        after = (
            db_session.query(UploadedImage).filter(UploadedImage.user_id == user_id).count()
        )
        assert after == before

    def test_empty_file_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = _upload(client, b"")

        assert response.status_code == 422
        assert response.json()["success"] is False

    def test_oversized_file_returns_413(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        oversized = b"a" * (10 * 1024 * 1024 + 1)

        response = _upload(client, oversized)

        assert response.status_code == 413

    def test_unsupported_format_returns_415(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = _upload(client, make_image_bytes(300, 300, "JPEG"), content_type="image/gif")

        assert response.status_code == 415

    def test_unreadable_file_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = _upload(client, b"not-a-real-image")

        assert response.status_code == 422

    def test_upload_without_a_session_is_rejected(self, client: TestClient) -> None:
        # TASK-5.3 superseded the prior anonymous-bootstrap behavior this
        # test used to pin ("issues a session cookie for a new identity") —
        # an unauthenticated call is now rejected outright, per
        # `API_SPEC.md` §4's confirmed authentication requirement.
        response = _upload(client, make_image_bytes(300, 300, "JPEG"))

        assert response.status_code == 401
        assert SESSION_COOKIE_NAME not in response.cookies


class TestGetImageStatus:
    def test_owner_can_check_status(
        self, client: TestClient, db_session: Session, pass_guidelines: None
    ) -> None:
        _authenticate(client, db_session)
        created = _upload(client, make_image_bytes(400, 400, "JPEG"))
        image_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/images/{image_id}")

        assert response.status_code == 200
        assert response.json()["data"]["validation_status"] == "valid"

    def test_guideline_reject_returns_422_without_creating_a_status_row(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        before = (
            db_session.query(UploadedImage).filter(UploadedImage.user_id == user_id).count()
        )
        response = _upload(client, make_image_bytes(10, 10, "JPEG"))

        assert response.status_code == 422
        assert response.json()["success"] is False
        after = (
            db_session.query(UploadedImage).filter(UploadedImage.user_id == user_id).count()
        )
        assert after == before

    def test_non_owner_gets_403(
        self, client: TestClient, db_session: Session, pass_guidelines: None
    ) -> None:
        _authenticate(client, db_session)
        created = _upload(client, make_image_bytes(300, 300, "JPEG"))
        image_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)  # a different identity

        response = client.get(f"/api/v1/images/{image_id}")

        assert response.status_code == 403

    def test_missing_id_gets_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.get("/api/v1/images/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404

    def test_missing_session_gets_401(self, client: TestClient) -> None:
        response = client.get("/api/v1/images/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 401
