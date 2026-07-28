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
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.modules.upload.router import router as upload_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.upload.conftest import make_image_bytes

TEST_SECRET = "test-session-secret"


@pytest.fixture()
def app(db_session: Session, tmp_path: Path) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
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

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.include_router(upload_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _pin_session(client: TestClient, response) -> None:
    client.cookies.set(SESSION_COOKIE_NAME, response.cookies[SESSION_COOKIE_NAME])


def _upload(client: TestClient, data: bytes, content_type: str = "image/jpeg"):
    return client.post("/api/v1/images/upload", files={"file": ("photo.jpg", data, content_type)})


class TestUploadImage:
    def test_valid_image_returns_201(self, client: TestClient) -> None:
        response = _upload(client, make_image_bytes(400, 400, "JPEG"))

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["data"]["validation_status"] == "valid"
        assert body["data"]["mime_type"] == "image/jpeg"
        assert body["data"]["file_size_bytes"] > 0

    def test_too_small_image_is_persisted_as_rejected_with_201(self, client: TestClient) -> None:
        response = _upload(client, make_image_bytes(10, 10, "JPEG"))

        assert response.status_code == 201
        body = response.json()
        assert body["data"]["validation_status"] == "rejected"

    def test_empty_file_returns_422(self, client: TestClient) -> None:
        response = _upload(client, b"")

        assert response.status_code == 422
        assert response.json()["success"] is False

    def test_oversized_file_returns_413(self, client: TestClient) -> None:
        oversized = b"a" * (10 * 1024 * 1024 + 1)

        response = _upload(client, oversized)

        assert response.status_code == 413

    def test_unsupported_format_returns_415(self, client: TestClient) -> None:
        response = _upload(client, make_image_bytes(300, 300, "JPEG"), content_type="image/gif")

        assert response.status_code == 415

    def test_unreadable_file_returns_422(self, client: TestClient) -> None:
        response = _upload(client, b"not-a-real-image")

        assert response.status_code == 422

    def test_upload_issues_a_session_cookie_for_a_new_identity(self, client: TestClient) -> None:
        response = _upload(client, make_image_bytes(300, 300, "JPEG"))

        assert SESSION_COOKIE_NAME in response.cookies


class TestGetImageStatus:
    def test_owner_can_check_status(self, client: TestClient) -> None:
        created = _upload(client, make_image_bytes(400, 400, "JPEG"))
        _pin_session(client, created)
        image_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/images/{image_id}")

        assert response.status_code == 200
        assert response.json()["data"]["validation_status"] == "valid"

    def test_rejected_image_status_includes_reason(self, client: TestClient) -> None:
        created = _upload(client, make_image_bytes(10, 10, "JPEG"))
        _pin_session(client, created)
        image_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/images/{image_id}")

        assert response.json()["data"]["validation_status"] == "rejected"
        assert response.json()["data"]["rejection_reason"]

    def test_non_owner_gets_403(self, client: TestClient) -> None:
        created = _upload(client, make_image_bytes(300, 300, "JPEG"))
        image_id = created.json()["data"]["id"]
        # Deliberately do not pin the session, so the next call bootstraps a
        # different anonymous identity.
        client.cookies.clear()

        response = client.get(f"/api/v1/images/{image_id}")

        assert response.status_code == 403

    def test_missing_id_gets_404(self, client: TestClient) -> None:
        response = client.get("/api/v1/images/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404
